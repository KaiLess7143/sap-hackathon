"""Gym-like single-learner wrapper around simulator.Engine (PLAN.md §2-3).

One learner team (id 0) is driven by external actions passed to `step()`.
The other teams in the game ("opponents") act internally every round/tick
via an Opponent object (HeuristicBot, or a frozen policy snapshot from
league.py) — the caller never sees their decisions, only the resulting
state and reward.

Action spaces (all discrete/multi-discrete, chosen over continuous Gaussian
heads for faster, more robust convergence on a short training budget —
PLAN.md §3):

  AUCTION  (one decision per store round):
    participate   : 2   (0=pass, 1=bid)
    bid_bucket    : 7   (fraction of balance, see BID_BUCKETS)

  PLAYING  (one decision per store SLOT — up to MAX_STORES_PER_TEAM slots —
  per tick; a slot is a no-op if the team doesn't own a store there):
    price_bucket    : 6   (fraction of the reservation price, PRICE_BUCKETS)
    contract_action : 3   (0=none, 1=sign new, 2=cancel oldest live contract)
    supplier        : num_suppliers   (which supplier to sign with)
    qty_bucket      : 4   (fraction of min(shelf capacity, supplier capacity))
    markup_bucket   : 4   (offeredPrice = supplier price * (1+markup))
    duration_bucket : 3   (fraction of Engine.max_duration_ticks())
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol

from .simulator.engine import AUCTION, FINISHED, LOBBY, PLAYING, Engine
from .simulator.map_loader import GameMap

BID_BUCKETS = [0.01, 0.03, 0.05, 0.10, 0.15, 0.25, 0.40]
PRICE_BUCKETS = [0.20, 0.35, 0.50, 0.65, 0.80, 0.95]
QTY_BUCKETS = [0.25, 0.50, 0.75, 1.00]
MARKUP_BUCKETS = [0.0, 0.10, 0.25, 0.50]
DURATION_BUCKETS = [0.4, 0.7, 1.0]
CONTRACT_NONE, CONTRACT_SIGN, CONTRACT_CANCEL = 0, 1, 2
REWARD_SCALE = 1_000.0  # net-worth deltas are thousands; keep the critic's targets numerically stable


class Opponent(Protocol):
    def decide_bid(self, engine: Engine, store_id: int) -> Optional[int]: ...
    def act_playing(self, engine: Engine) -> None: ...


@dataclass
class ActionSpaceSizes:
    participate: int = 2
    bid_bucket: int = len(BID_BUCKETS)
    price_bucket: int = len(PRICE_BUCKETS)
    contract_action: int = 3
    qty_bucket: int = len(QTY_BUCKETS)
    markup_bucket: int = len(MARKUP_BUCKETS)
    duration_bucket: int = len(DURATION_BUCKETS)
    num_suppliers: int = 7  # overwritten from the real map at Env construction


def bid_from_auction_action(engine: Engine, team_id: int, participate: int, bid_bucket: int) -> Optional[int]:
    if not participate or engine.current_auction_store is None:
        return None
    team = engine.teams[team_id]
    if team.balance < 1:
        return None
    # A store has no resale value. Keep cash to purchase the first supply
    # contracts even if the policy samples its highest auction bucket.
    reserve = int(engine.starting_balance * 0.20)
    available = team.balance - reserve
    if available < 1:
        return None
    amount = int(engine.starting_balance * BID_BUCKETS[bid_bucket])
    return max(1, min(amount, available))


def apply_playing_action(engine: Engine, team_id: int, store_id: int, action: dict) -> None:
    """Applies one store-slot's PLAYING sub-action (price + contract)."""
    reservation = engine._reservation_price  # noqa: SLF001 — same module family
    price = max(1, round(PRICE_BUCKETS[action["price_bucket"]] * reservation))
    engine.set_price(team_id, store_id, price)

    contract_action = action["contract_action"]
    if contract_action == CONTRACT_SIGN:
        team = engine.teams[team_id]
        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE") and c.store_id == store_id]
        # A second prepaid pipeline while a contract has several deliveries
        # left usually overfills the shelf and destroys the remaining cash.
        if any(c.end_tick > engine.tick + 1 for c in live):
            return
        supplier = engine.map.suppliers[action["supplier"] % len(engine.map.suppliers)]
        store = engine.map.stores[store_id]
        max_qty = max(1, min(store.shelf_capacity, supplier.capacity_per_tick))
        qty = max(1, round(QTY_BUCKETS[action["qty_bucket"]] * max_qty))
        offered_price = max(supplier.price_per_unit, round(supplier.price_per_unit * (1 + MARKUP_BUCKETS[action["markup_bucket"]])))
        duration = max(1, round(DURATION_BUCKETS[action["duration_bucket"]] * engine.max_duration_ticks()))
        if duration < 2:
            return  # one-tick contracts always expire before first delivery
        budget = min(int(engine.starting_balance * 0.20), int(team.balance * 0.50))
        qty = min(qty, budget // (offered_price * duration))
        if qty < 1:
            return
        engine.sign_contract(team_id, store_id, supplier.id, qty, offered_price, duration)
    elif contract_action == CONTRACT_CANCEL:
        team = engine.teams[team_id]
        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE") and c.store_id == store_id]
        if live:
            oldest = min(live, key=lambda c: c.submitted_tick)
            engine.cancel_contract(team_id, oldest.id)


def encode_observation(engine: Engine, team_id: int, max_store_slots: int = 24, max_zones: int = 8) -> list[float]:
    """Fixed-size observation vector, restricted to what the real API would
    expose a team (own stores private, everything else public) — PLAN.md §2."""
    team = engine.teams[team_id]
    phase_onehot = [1.0 if engine.phase == p else 0.0 for p in (LOBBY, AUCTION, PLAYING, FINISHED)]
    tick_frac = engine.tick / max(1, engine.playing_ticks)
    balance_frac = min(2.0, team.balance / max(1, engine.starting_balance))
    current_store = engine.current_auction_store

    store_feats: list[float] = []
    for sid, store in enumerate(engine.map.stores[:max_store_slots]):
        owner = engine.store_owner[sid]
        is_mine = 1.0 if owner == team_id else 0.0
        is_rival = 1.0 if owner not in (-1, team_id) else 0.0
        stock_frac = (engine.store_stock[sid] / store.shelf_capacity) if is_mine else 0.0
        price_frac = (engine.store_price[sid] / max(1.0, engine._reservation_price)) if is_mine else 0.0  # noqa: SLF001
        is_current = 1.0 if sid == current_store else 0.0
        store_feats.extend([
            engine.store_rating[sid] / 5.0, is_mine, is_rival,
            store.shelf_capacity / 500.0, stock_frac, price_frac, is_current,
        ])
    store_feats.extend([0.0] * 7 * max(0, max_store_slots - len(engine.map.stores)))

    supplier_feats: list[float] = []
    for supplier in engine.map.suppliers:
        used = engine.supplier_used_capacity[supplier.id]
        supplier_feats.extend([supplier.price_per_unit / 30.0, used / max(1, supplier.capacity_per_tick)])

    zone_feats = [z.population / 500.0 for z in engine.map.zones[:max_zones]]
    zone_feats.extend([0.0] * max(0, max_zones - len(engine.map.zones)))

    # No running high-bid signal: our auction is a one-shot sealed bid per
    # round (see engine.py docstring), so there is nothing to show here yet.
    auction_high_bid_frac = 0.0
    stores_owned_frac = len(team.owned_stores) / max(1, engine.max_stores_per_team)
    auction_progress = (engine._auction_index / max(1, len(engine._auction_order))) if engine.phase == AUCTION else 1.0  # noqa: SLF001

    return (
        phase_onehot + [tick_frac, balance_frac] + store_feats + supplier_feats + zone_feats
        + [auction_high_bid_frac, stores_owned_frac, auction_progress]
    )


OBS_DIM = 4 + 2 + 7 * 24 + 2 * 7 + 8 + 3


class SpiceRushEnv:
    """One episode = one full game (AUCTION through FINISHED) for team 0."""

    def __init__(self, game_map: GameMap, opponents: list[Opponent], starting_balance: int = 100_000,
                 playing_ticks: int = 200, seed: Optional[int] = None):
        self.game_map = game_map
        self.opponents = opponents
        self.starting_balance = starting_balance
        self.playing_ticks = playing_ticks
        self.seed = seed
        self.engine: Optional[Engine] = None
        self._prev_net_worth = 0.0

    @property
    def learner_id(self) -> int:
        return 0

    def reset(self) -> list[float]:
        import random
        team_ids = list(range(1 + len(self.opponents)))
        rng = random.Random(self.seed)
        self.engine = Engine(
            self.game_map, team_ids, starting_balance=self.starting_balance,
            playing_ticks=self.playing_ticks, rng=rng,
        )
        self._prev_net_worth = self.engine.net_worth(self.learner_id)
        self._advance_opponents_only_until_learner_turn()
        return encode_observation(self.engine, self.learner_id)

    def _advance_opponents_only_until_learner_turn(self) -> None:
        """No-op placeholder: both phases always need the learner's input for
        every round/tick in this design, so there is nothing to skip. Kept
        as an explicit seam in case a future decision_interval > 1 needs it."""
        return

    def step(self, action: dict) -> tuple[list[float], float, bool, dict]:
        engine = self.engine
        assert engine is not None, "call reset() first"

        if engine.phase == AUCTION:
            store_id = engine.current_auction_store
            bids = {self.learner_id: bid_from_auction_action(engine, self.learner_id, action["participate"], action["bid_bucket"])}
            for opp_id, opp in zip(range(1, len(self.opponents) + 1), self.opponents):
                bids[opp_id] = opp.decide_bid(engine, store_id)
            engine.step_auction_round(bids)
        elif engine.phase == PLAYING:
            slots = list(engine.teams[self.learner_id].owned_stores)
            for i, sub_action in enumerate(action["playing"]):
                if i < len(slots):
                    apply_playing_action(engine, self.learner_id, slots[i], sub_action)
            for opp in self.opponents:
                opp.act_playing(engine)
            engine.step_tick()
        else:
            raise RuntimeError(f"step() called in terminal phase {engine.phase}")

        net_worth = engine.net_worth(self.learner_id)
        reward = (net_worth - self._prev_net_worth) / REWARD_SCALE
        self._prev_net_worth = net_worth
        done = engine.phase == FINISHED
        obs = encode_observation(engine, self.learner_id) if not done else [0.0] * OBS_DIM
        info = {"net_worth": net_worth, "phase": engine.phase, "tick": engine.tick}
        return obs, reward, done, info
