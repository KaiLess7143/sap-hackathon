"""A fast, single-process re-implementation of the SpiceRush game rules
(docs/GAME_MANUAL.md), for RL training. Not the real server — see
"Known approximations" below and bot/training/README.md for the validation
plan (sim_validate.py) before trusting policies trained on this.

Known approximations vs. the real server:
  - Auction: the real server runs live, incremental bidding over a 10s
    window per round. Here each team submits exactly ONE sealed bid per
    store (or passes); the highest valid bid wins, using the same
    affordability/cap resolution rule as the real "closing" algorithm. The
    back-and-forth raising dynamic within a round is not modeled.
  - Everything in PLAYING (contracts, pricing, demand, rating, scoring) is
    implemented tick-for-tick exactly per the manual's formulas.

This module simulates ONE game. Running many games in parallel (for RL
rollout throughput) is done by holding a list of independent `Engine`
instances (see env.py) — there is no cross-game numpy batching, since
auction/contract state is inherently per-team and not a fixed-shape tensor.
If more raw throughput is needed later, parallelize that list with
multiprocessing; not needed for the training budget in PLAN.md.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .map_loader import GameMap

LOBBY, AUCTION, PLAYING, FINISHED = "LOBBY", "AUCTION", "PLAYING", "FINISHED"

# Game-rule constants from docs/GAME_MANUAL.md (server defaults).
DEMAND_PER_CUSTOMER = 1.5
DEMAND_ELASTICITY_K = 3
FULFILLMENT_TARGET = 0.8
FULFILLMENT_REWARD_SCALE = 0.02
STOCKOUT_PENALTY_SCALE = 0.05
RATING_DELTA_SCALE = 0.05
RATING_FLOOR, RATING_CEILING = 0.5, 5.0
INITIAL_RATING = 3.0
CONTRACT_CANCEL_PENALTY_PERCENT = 20
MAX_CONTRACT_DURATION_FRACTION = 0.1
MAX_STORES_PER_TEAM = 2
MIN_BID, MAX_BID = 1, 1_000_000


@dataclass
class Contract:
    id: int
    team_id: int
    supplier_id: int
    store_id: int
    quantity_per_tick: int
    offered_price: int
    duration_ticks: int
    submitted_tick: int
    status: str = "QUEUED"  # QUEUED, ACTIVE, EXPIRED, CANCELLED
    start_tick: Optional[int] = None
    end_tick: int = 0  # fixed at submission: submitted_tick + duration_ticks

    @property
    def original_cost(self) -> int:
        return self.offered_price * self.quantity_per_tick * self.duration_ticks

    def cancellation_value(self, current_tick: int) -> int:
        """Current refund-with-penalty value, used in net worth (manual
        "The Goal") and as the DELETE /contracts/{id} refund."""
        if self.status == "QUEUED":
            remaining_ticks = self.duration_ticks
        elif self.status == "ACTIVE":
            remaining_ticks = max(0, self.duration_ticks - (current_tick - self.start_tick))
        else:
            return 0
        remaining_cost = self.offered_price * self.quantity_per_tick * remaining_ticks
        refund = remaining_cost - math.floor(remaining_cost * CONTRACT_CANCEL_PENALTY_PERCENT / 100)
        return max(0, min(refund, self.original_cost))


@dataclass
class TeamState:
    id: int
    balance: int
    owned_stores: set = field(default_factory=set)
    contracts: dict[int, Contract] = field(default_factory=dict)


class Engine:
    """One game. team_ids are small ints 0..N-1 (map 1:1 to RL agent seats)."""

    def __init__(self, game_map: GameMap, team_ids: list[int], starting_balance: int = 100_000,
                 playing_ticks: int = 200, max_stores_per_team: int = MAX_STORES_PER_TEAM,
                 rng: Optional[random.Random] = None):
        self.map = game_map
        self.playing_ticks = playing_ticks
        self.max_stores_per_team = max_stores_per_team
        self.rng = rng or random.Random()

        self.phase = LOBBY
        self.tick = 0
        self._next_contract_id = 1
        self.starting_balance = starting_balance

        self.teams: dict[int, TeamState] = {t: TeamState(id=t, balance=starting_balance) for t in team_ids}

        num_stores = len(game_map.stores)
        num_suppliers = len(game_map.suppliers)
        self.store_owner = [-1] * num_stores
        self.store_rating = [INITIAL_RATING] * num_stores
        self.store_price = [0] * num_stores
        self.store_stock = [0] * num_stores
        self.supplier_used_capacity = [0] * num_suppliers

        self._reservation_price = DEMAND_ELASTICITY_K * game_map.avg_wholesale_cost
        self._min_supplier_price = min(s.price_per_unit for s in game_map.suppliers)

        self._auction_order = list(range(num_stores))
        self.rng.shuffle(self._auction_order)
        self._auction_index = 0
        self.last_auction_result: Optional[dict] = None

        self.phase = AUCTION

    # ---------------------------------------------------------------- auction

    @property
    def current_auction_store(self) -> Optional[int]:
        if self.phase != AUCTION or self._auction_index >= len(self._auction_order):
            return None
        return self._auction_order[self._auction_index]

    def step_auction_round(self, bids: dict[int, Optional[int]]) -> dict:
        """bids: team_id -> integer bid (None/0 = pass). Resolves one store,
        then advances to the next store or to PLAYING if that was the last."""
        assert self.phase == AUCTION
        store_id = self.current_auction_store
        assert store_id is not None

        candidates = []
        for team_id, amount in bids.items():
            if not amount:
                continue
            team = self.teams[team_id]
            if not (MIN_BID <= amount <= MAX_BID):
                continue
            if amount > team.balance:
                continue
            candidates.append((amount, team_id))
        candidates.sort(key=lambda x: (-x[0], x[1]))

        winner = None
        for amount, team_id in candidates:
            if len(self.teams[team_id].owned_stores) < self.max_stores_per_team:
                winner = (team_id, amount)
                break

        if winner:
            team_id, amount = winner
            self.teams[team_id].balance -= amount
            self.teams[team_id].owned_stores.add(store_id)
            self.store_owner[store_id] = team_id

        self.last_auction_result = {"store_id": store_id, "winner": winner}
        self._auction_index += 1
        if self._auction_index >= len(self._auction_order):
            self.phase = PLAYING
        return self.last_auction_result

    # ---------------------------------------------------------------- pricing

    def set_price(self, team_id: int, store_id: int, price: int) -> bool:
        if self.phase not in (AUCTION, PLAYING):
            return False
        if self.store_owner[store_id] != team_id:
            return False
        if not (1 <= price <= 1_000_000):
            return False
        self.store_price[store_id] = price
        return True

    # -------------------------------------------------------------- contracts

    def max_duration_ticks(self) -> int:
        return max(1, math.floor(self.playing_ticks * MAX_CONTRACT_DURATION_FRACTION))

    def sign_contract(self, team_id: int, store_id: int, supplier_id: int,
                       quantity_per_tick: int, offered_price: int, duration_ticks: int) -> Optional[int]:
        if self.phase != PLAYING:
            return None
        if self.store_owner[store_id] != team_id:
            return None
        supplier = self.map.suppliers[supplier_id]
        if offered_price < supplier.price_per_unit or offered_price > 1_000_000:
            return None
        if quantity_per_tick <= 0 or quantity_per_tick > supplier.capacity_per_tick:
            return None
        if duration_ticks <= 0 or duration_ticks > self.max_duration_ticks():
            return None
        cost = offered_price * quantity_per_tick * duration_ticks
        team = self.teams[team_id]
        if cost > team.balance:
            return None
        team.balance -= cost
        contract = Contract(
            id=self._next_contract_id, team_id=team_id, supplier_id=supplier_id, store_id=store_id,
            quantity_per_tick=quantity_per_tick, offered_price=offered_price, duration_ticks=duration_ticks,
            submitted_tick=self.tick, end_tick=self.tick + duration_ticks,
        )
        self._next_contract_id += 1
        team.contracts[contract.id] = contract
        return contract.id

    def cancel_contract(self, team_id: int, contract_id: int) -> Optional[int]:
        if self.phase != PLAYING:
            return None
        team = self.teams[team_id]
        contract = team.contracts.get(contract_id)
        if contract is None or contract.status not in ("QUEUED", "ACTIVE"):
            return None
        refund = contract.cancellation_value(self.tick)
        if contract.status == "ACTIVE":
            self.supplier_used_capacity[contract.supplier_id] -= contract.quantity_per_tick
        contract.status = "CANCELLED"
        team.balance += refund
        return refund

    # -------------------------------------------------------------------- tick

    def step_tick(self) -> None:
        """Advances PLAYING by exactly one tick, per the 8 steps in
        docs/GAME_MANUAL.md "What the server does each tick, in order"."""
        assert self.phase == PLAYING
        self.tick += 1

        # 2. deliver ACTIVE contracts' quantityPerTick, capped by shelf space.
        for team in self.teams.values():
            for c in team.contracts.values():
                if c.status == "ACTIVE" and c.start_tick is not None and c.start_tick < self.tick <= c.end_tick:
                    free = self.map.stores[c.store_id].shelf_capacity - self.store_stock[c.store_id]
                    self.store_stock[c.store_id] += max(0, min(c.quantity_per_tick, free))

        # 3. expire overdue QUEUED, then activate queued (by offeredPrice desc).
        all_contracts = [c for team in self.teams.values() for c in team.contracts.values()]
        for c in all_contracts:
            if c.status == "QUEUED" and self.tick >= c.end_tick:
                c.status = "EXPIRED"
        queued = sorted(
            (c for c in all_contracts if c.status == "QUEUED"),
            key=lambda c: -c.offered_price,
        )
        for c in queued:
            supplier = self.map.suppliers[c.supplier_id]
            free_capacity = supplier.capacity_per_tick - self.supplier_used_capacity[c.supplier_id]
            if c.quantity_per_tick <= free_capacity:
                c.status = "ACTIVE"
                c.start_tick = self.tick
                self.supplier_used_capacity[c.supplier_id] += c.quantity_per_tick

        # 4. expire ACTIVE at endTick, release capacity.
        for c in all_contracts:
            if c.status == "ACTIVE" and self.tick >= c.end_tick:
                c.status = "EXPIRED"
                self.supplier_used_capacity[c.supplier_id] -= c.quantity_per_tick

        # 5. shop.
        sold_by_store_zone: dict[tuple[int, int], int] = {}
        willing_by_store_zone: dict[tuple[int, int], int] = {}
        for zone in self.map.zones:
            eligible = [sid for sid in zone.store_ids if self.store_owner[sid] != -1]
            total_rating = sum(self.store_rating[sid] for sid in eligible)
            if total_rating <= 0:
                continue
            for sid in eligible:
                customers = round(zone.population * self.store_rating[sid] / total_rating)
                max_demand = round(customers * DEMAND_PER_CUSTOMER)
                price = self.store_price[sid]
                frac = max(0.0, 1 - price / self._reservation_price) if price > 0 else 1.0
                willing = round(max_demand * frac)
                willing_by_store_zone[(sid, zone.id)] = willing

        for sid, store in enumerate(self.map.stores):
            if self.store_owner[sid] == -1:
                continue
            zone_willing = {zid: willing_by_store_zone.get((sid, zid), 0) for zid in store.zone_ids}
            total_willing = sum(zone_willing.values())
            stock = self.store_stock[sid]
            if total_willing <= 0 or stock <= 0:
                for zid in store.zone_ids:
                    sold_by_store_zone[(sid, zid)] = 0
                continue
            # Split shared stock across zones proportional to willing demand;
            # largest-remainder method, ties to lower zone id.
            shares = {zid: stock * w / total_willing for zid, w in zone_willing.items()}
            alloc = {zid: int(math.floor(s)) for zid, s in shares.items()}
            remainder = stock - sum(alloc.values())
            order = sorted(store.zone_ids, key=lambda zid: (-(shares[zid] - alloc[zid]), zid))
            for zid in order[:remainder]:
                alloc[zid] += 1
            total_sold = 0
            for zid in store.zone_ids:
                sold = min(zone_willing[zid], alloc[zid])
                sold_by_store_zone[(sid, zid)] = sold
                total_sold += sold
                self.teams[self.store_owner[sid]].balance += sold * self.store_price[sid]
            self.store_stock[sid] -= total_sold

        # 6. re-rate.
        for zone in self.map.zones:
            zone_sold_value = sum(
                sold_by_store_zone.get((sid, zone.id), 0) * self.store_price[sid] for sid in zone.store_ids
            )
            zone_sold_units = sum(sold_by_store_zone.get((sid, zone.id), 0) for sid in zone.store_ids)
            sellers = sum(1 for sid in zone.store_ids if sold_by_store_zone.get((sid, zone.id), 0) > 0)
            zone_avg_price = zone_sold_value / zone_sold_units if zone_sold_units > 0 else 0.0
            zone._avg_price = zone_avg_price if sellers >= 2 else 0.0  # type: ignore[attr-defined]

        for sid, store in enumerate(self.map.stores):
            if self.store_owner[sid] == -1:
                continue
            willing_total = sum(willing_by_store_zone.get((sid, zid), 0) for zid in store.zone_ids)
            sold_total = sum(sold_by_store_zone.get((sid, zid), 0) for zid in store.zone_ids)
            fulfillment_adj = 0.0
            if willing_total > 0:
                gap = sold_total / willing_total - FULFILLMENT_TARGET
                scale = FULFILLMENT_REWARD_SCALE if gap >= 0 else STOCKOUT_PENALTY_SCALE
                fulfillment_adj = gap * scale
            price_adj = 0.0
            if sold_total > 0:
                acc = 0.0
                for zid in store.zone_ids:
                    zone = self.map.zones[zid]
                    zone_avg = getattr(zone, "_avg_price", 0.0)
                    units = sold_by_store_zone.get((sid, zid), 0)
                    if zone_avg > 0 and units > 0:
                        delta = (zone_avg - self.store_price[sid]) / zone_avg * RATING_DELTA_SCALE
                        acc += units * delta
                price_adj = acc / sold_total
            new_rating = self.store_rating[sid] + fulfillment_adj + price_adj
            self.store_rating[sid] = max(RATING_FLOOR, min(RATING_CEILING, new_rating))

        # 7. score + finish.
        if self.tick >= self.playing_ticks:
            self.phase = FINISHED

    # ------------------------------------------------------------------- score

    def net_worth(self, team_id: int) -> float:
        """Score formula from docs/GAME_MANUAL.md "The Goal"."""
        team = self.teams[team_id]
        inventory_value = sum(
            self.store_stock[sid] * self._min_supplier_price for sid in team.owned_stores
        )
        contracts_value = sum(c.cancellation_value(self.tick) for c in team.contracts.values())
        return team.balance + inventory_value + contracts_value
