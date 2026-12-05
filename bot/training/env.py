"""Gym-like single-learner wrapper around simulator.Engine (PLAN.md §2-3).

One learner team (id 0) is driven by external actions passed to `step()`.
The other teams in the game ("opponents") act internally every round/tick
via an Opponent object (HeuristicBot, or a frozen policy snapshot from
league.py) — the caller never sees their decisions, only the resulting
state and reward.

Action spaces (all discrete/multi-discrete, chosen over continuous Gaussian
heads for faster, more robust convergence on a short training budget —
PLAN.md §3):

  AUCTION  (one decision per auction_decision_ms, default 500 virtual ms):
    auction_store : 24  (masked to currently open rounds)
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
from .simulator.rules import GameRules, java_round

MAX_STORES, MAX_ZONES, MAX_SUPPLIERS = 24, 8, 7
OBSERVATION_VERSION = 4
MAX_RIVALS, RIVAL_FEATURES = 15, 6

BID_BUCKETS = [0.0, 0.01, 0.03, 0.05, 0.10, 0.20, 0.40]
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
    auction_store: int = MAX_STORES
    participate: int = 2
    bid_bucket: int = len(BID_BUCKETS)
    price_bucket: int = len(PRICE_BUCKETS)
    contract_action: int = 3
    qty_bucket: int = len(QTY_BUCKETS)
    markup_bucket: int = len(MARKUP_BUCKETS)
    duration_bucket: int = len(DURATION_BUCKETS)
    num_suppliers: int = 7  # overwritten from the real map at Env construction


def bid_from_auction_action(engine: Engine, team_id: int, participate: int, bid_bucket: int,
                            store_id: int | None = None) -> Optional[int]:
    if not participate:
        return None
    store_id = engine.current_auction_store if store_id is None else store_id
    auction = engine.round_for_store(store_id)
    team = engine.teams[team_id]
    if auction is None or len(team.owned_stores) >= engine.max_stores_per_team:
        return None
    if auction.high_bid and auction.high_bid.team_id == team_id:
        return None
    minimum = max(engine.rules.auction_min_bid, auction.high_bid.amount + 1 if auction.high_bid else 1)
    # Stores have no resale value; reserve cash for the first supply contract.
    available = min(team.balance - int(engine.starting_balance * 0.20), engine.rules.auction_max_bid)
    if minimum > available:
        return None
    amount = max(minimum, int(team.balance * BID_BUCKETS[bid_bucket]))
    return min(amount, available)


# A team without a shop cannot trade in the playing phase. The auction outcome
# must dominate the starting cash that a passive policy would otherwise keep.
NO_STORE_PENALTY = 300.0


def apply_playing_action(engine: Engine, team_id: int, store_id: int, action: dict) -> None:
    """Applies one store-slot's PLAYING sub-action (price + contract)."""
    reservation = engine._reservation_price  # noqa: SLF001 — same module family
    price = max(1, java_round(PRICE_BUCKETS[action["price_bucket"]] * reservation))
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
        qty = max(1, java_round(QTY_BUCKETS[action["qty_bucket"]] * max_qty))
        offered_price = max(supplier.price_per_unit, java_round(supplier.price_per_unit * (1 + MARKUP_BUCKETS[action["markup_bucket"]])))
        duration = max(1, java_round(DURATION_BUCKETS[action["duration_bucket"]] * engine.max_duration_ticks()))
        if duration < 2:
            return  # one-tick contracts expire before their first delivery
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


def validate_training_map(game_map, rules):
    if len(game_map.stores) > MAX_STORES or len(game_map.zones) > MAX_ZONES or len(game_map.suppliers) > MAX_SUPPLIERS:
        raise ValueError("Map exceeds encoder capacity (24 stores / 8 zones / 7 suppliers); enlarge encoder and retrain")
    if rules.auction_max_stores_per_team > 2:
        raise ValueError("Policy supports at most 2 owned stores; enlarge policy slots and retrain")


def encode_observation(engine: Engine, team_id: int) -> list[float]:
    """Public map/auction state plus own inventory and supply commitments.

    Dense map indices are local; runtime external IDs stay in GameMap.source_id.
    No private rival contract or stock state enters this vector.
    """
    validate_training_map(engine.map, engine.rules)
    if len(engine.teams) - 1 > MAX_RIVALS:
        raise ValueError(f"Observation supports at most {MAX_RIVALS} rivals; enlarge and retrain")
    team = engine.teams[team_id]
    scale = max(1, engine.starting_balance)
    obs = [float(engine.phase == p) for p in (LOBBY, AUCTION, PLAYING, FINISHED)]
    obs += [engine.tick / engine.playing_ticks, team.balance / scale]
    for sid in range(MAX_STORES):
        if sid >= len(engine.map.stores):
            obs += [0.0] * STORE_FEATURES
            continue
        store = engine.map.stores[sid]
        owner = engine.store_owner[sid]
        mine = owner == team_id
        visible = mine or engine.rules.public_store_visibility
        auction = engine.round_for_store(sid)
        high = auction.high_bid if auction else None
        obs += [engine.store_rating[sid] / engine.rules.max_rating, float(mine),
                float(owner not in (-1, team_id)), store.shelf_capacity / 500.0,
                engine.store_stock[sid] / store.shelf_capacity if visible else 0.0,
                engine.store_price[sid] / engine._reservation_price if visible else 0.0,
                float(auction is not None)]
        obs += [float(zid in store.zone_ids) for zid in range(MAX_ZONES)]
        obs += [high.amount / scale if high else 0.0, float(high is not None and high.team_id == team_id),
                max(0, auction.ends_at_ms - engine.now_ms) / engine.rules.auction_round_duration_ms if auction else 0.0]
    for supplier_id in range(MAX_SUPPLIERS):
        if supplier_id >= len(engine.map.suppliers):
            obs += [0.0] * 4
            continue
        supplier = engine.map.suppliers[supplier_id]
        queued = sum(c.quantity_per_tick for t in engine.teams.values() for c in t.contracts.values()
                     if c.supplier_id == supplier_id and c.status == "QUEUED") if engine.rules.expose_queued_demand else 0
        obs += [supplier.price_per_unit / 30.0, supplier.capacity_per_tick / 1000.0,
                engine.supplier_used_capacity[supplier_id] / supplier.capacity_per_tick,
                queued / supplier.capacity_per_tick]
    obs += [z.population / 500.0 for z in engine.map.zones] + [0.0] * (MAX_ZONES - len(engine.map.zones))
    live = [c for c in team.contracts.values() if c.status in ("ACTIVE", "QUEUED")]
    for sid in range(MAX_STORES):
        for supplier_id in range(MAX_SUPPLIERS):
            contracts = [c for c in live if c.store_id == sid and c.supplier_id == supplier_id]
            obs += [sum(c.quantity_per_tick for c in contracts if c.status == "ACTIVE") / 500.0,
                    sum(c.quantity_per_tick for c in contracts if c.status == "QUEUED") / 500.0,
                    min((max(0, c.end_tick - engine.tick) for c in contracts), default=0) / engine.playing_ticks,
                    max((max(0, c.end_tick - engine.tick) for c in contracts), default=0) / engine.playing_ticks,
                    sum(c.cancellation_value(engine.tick, engine.rules.contract_cancel_penalty_percent)
                        for c in contracts) / scale]
    last = engine._last_bid_attempt.get(team_id, -engine.rules.auction_bid_cooldown_ms)
    obs += [len(team.owned_stores) / engine.max_stores_per_team,
            engine._auction_index / max(1, len(engine._auction_order)),
            max(0, engine.rules.auction_bid_cooldown_ms - (engine.now_ms - last)) / engine.rules.auction_bid_cooldown_ms,
            len(live) / engine.rules.max_live_contracts_per_team,
            len(team.contracts) / engine.rules.max_contracts_per_team]
    obs += engine.public_memory.rival_features(engine.teams, team_id, scale, MAX_RIVALS)
    obs += engine.public_memory.supplier_features(MAX_SUPPLIERS)
    return obs


STORE_FEATURES = 7 + MAX_ZONES + 3
OBS_DIM = (6 + MAX_STORES * STORE_FEATURES + MAX_SUPPLIERS * 4 + MAX_ZONES
           + MAX_STORES * MAX_SUPPLIERS * 5 + 5
           + MAX_RIVALS * RIVAL_FEATURES + MAX_SUPPLIERS)


class SpiceRushEnv:
    """One episode = one full game (AUCTION through FINISHED) for team 0."""

    def __init__(self, game_map: GameMap, opponents: list[Opponent], starting_balance: int = 100_000,
                 playing_ticks: int = 200, seed: Optional[int] = None,
                 rules: Optional[GameRules] = None, auction_decision_ms: int = 500):
        self.rules = rules or GameRules()
        validate_training_map(game_map, self.rules)
        if len(opponents) > MAX_RIVALS:
            raise ValueError(f"Training supports at most {MAX_RIVALS} opponents; enlarge and retrain")
        if type(auction_decision_ms) is not int or auction_decision_ms <= 0:
            raise ValueError("auction_decision_ms must be positive")
        self.auction_decision_ms = auction_decision_ms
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
            playing_ticks=self.playing_ticks, rng=rng, rules=self.rules,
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
        was_auction = engine.phase == AUCTION

        if engine.phase == AUCTION:
            requests = []
            sid = action["auction_store"]
            auction = engine.round_for_store(sid)
            if auction:
                amount = bid_from_auction_action(engine, self.learner_id, action["participate"], action["bid_bucket"], sid)
                requests.append((self.learner_id, auction.id, amount))
            for opp_id, opp in zip(range(1, len(self.opponents) + 1), self.opponents):
                if hasattr(opp, "decide_auction"):
                    sid, amount = opp.decide_auction(engine)
                    auction = engine.round_for_store(sid)
                    if auction:
                        requests.append((opp_id, auction.id, amount))
                else:
                    auction = engine.rng.choice(engine.open_rounds)
                    requests.append((opp_id, auction.id, opp.decide_bid(engine, auction.store_id)))
            engine.rng.shuffle(requests)
            for team_id, round_id, amount in requests:
                if amount is not None:
                    engine.submit_bid(team_id, round_id, amount)
            engine.advance_auction(self.auction_decision_ms)
        elif engine.phase == PLAYING:
            def learner_playing():
                slots = sorted(engine.teams[self.learner_id].owned_stores)
                for i, sub_action in enumerate(action["playing"]):
                    if i < len(slots):
                        apply_playing_action(engine, self.learner_id, slots[i], sub_action)

            turns = [learner_playing]
            turns.extend(lambda opp=opp: opp.act_playing(engine) for opp in self.opponents)
            engine.rng.shuffle(turns)
            for turn in turns:
                turn()
            engine.step_tick()
        else:
            raise RuntimeError(f"step() called in terminal phase {engine.phase}")

        net_worth = engine.net_worth(self.learner_id)
        reward = (net_worth - self._prev_net_worth) / REWARD_SCALE
        if was_auction and engine.phase != AUCTION and not engine.teams[self.learner_id].owned_stores:
            reward -= NO_STORE_PENALTY
        self._prev_net_worth = net_worth
        done = engine.phase == FINISHED
        obs = encode_observation(engine, self.learner_id) if not done else [0.0] * OBS_DIM
        info = {"net_worth": net_worth, "phase": engine.phase, "tick": engine.tick,
                "classification": engine.classification(self.learner_id) if done else None}
        return obs, reward, done, info
