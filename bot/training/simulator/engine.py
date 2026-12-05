"""Accelerated competition rules, pinned in rules.py.

Economic transitions follow the Java server. Auctions use a virtual clock and
ordered requests (auction.py). Network transport is not simulated. See README
for tested parity coverage and unspecified upstream ordering boundaries.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .map_loader import GameMap
from .auction import AuctionMixin
from .rules import GameRules, java_round
from .public_memory import PublicMemory

LOBBY, AUCTION, PLAYING, FINISHED = "LOBBY", "AUCTION", "PLAYING", "FINISHED"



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

    def cancellation_value(self, current_tick: int, penalty_percent: int = 20) -> int:
        """Current refund-with-penalty value, used in net worth (manual
        "The Goal") and as the DELETE /contracts/{id} refund."""
        if self.status == "QUEUED":
            if current_tick >= self.end_tick:
                return 0
            remaining_ticks = self.duration_ticks
        elif self.status == "ACTIVE":
            remaining_ticks = max(0, self.duration_ticks - (current_tick - self.start_tick))
        else:
            return 0
        remaining_cost = self.offered_price * self.quantity_per_tick * remaining_ticks
        refund = remaining_cost - remaining_cost * penalty_percent // 100
        return max(0, min(refund, self.original_cost))


@dataclass
class TeamState:
    id: int
    balance: int
    identified: bool = True  # training opponents identify before auction
    disqualified: bool = False
    total_revenue: int = 0
    owned_stores: set = field(default_factory=set)
    contracts: dict[int, Contract] = field(default_factory=dict)


class Engine(AuctionMixin):
    """One game. team_ids are small ints 0..N-1 (map 1:1 to RL agent seats)."""

    def __init__(self, game_map: GameMap, team_ids: list[int], starting_balance: int = 100_000,
                 playing_ticks: int = 200, max_stores_per_team: Optional[int] = None,
                 rng: Optional[random.Random] = None, rules: Optional[GameRules] = None,
                 auction_order: Optional[list[int]] = None):
        self.rules = rules or GameRules()
        if type(playing_ticks) is not int or not 1 <= playing_ticks <= 100000:
            raise ValueError("playing_ticks must be an integer in [1, 100000]")
        if type(starting_balance) is not int or starting_balance < 0:
            raise ValueError("starting_balance must be a nonnegative integer")
        self.map = game_map
        self.playing_ticks = playing_ticks
        self.max_stores_per_team = max_stores_per_team if max_stores_per_team is not None else self.rules.auction_max_stores_per_team
        self.rng = rng or random.Random()

        self.phase = LOBBY
        self.tick = 0
        self._next_contract_id = 1
        self.starting_balance = starting_balance

        self.teams: dict[int, TeamState] = {t: TeamState(id=t, balance=starting_balance) for t in team_ids}
        self.public_memory = PublicMemory(team_ids, starting_balance, len(game_map.suppliers))

        num_stores = len(game_map.stores)
        num_suppliers = len(game_map.suppliers)
        self.store_owner = [-1] * num_stores
        self.store_rating = [self.rules.initial_rating] * num_stores
        self.store_price = [0] * num_stores
        self.store_stock = [0] * num_stores
        self.supplier_used_capacity = [0] * num_suppliers

        self._reservation_price = self.rules.demand_elasticity_k * game_map.avg_wholesale_cost
        self._min_supplier_price = min(s.price_per_unit for s in game_map.suppliers)

        self._init_auction(auction_order)

    # ---------------------------------------------------------------- pricing

    def set_price(self, team_id: int, store_id: int, price: int) -> bool:
        if self.phase not in (AUCTION, PLAYING):
            return False
        if not self._owns(team_id, store_id):
            return False
        if type(price) is not int or not (1 <= price <= 1_000_000):
            return False
        self.store_price[store_id] = price
        return True

    # -------------------------------------------------------------- contracts

    def max_duration_ticks(self) -> int:
        return max(1, min(self.playing_ticks, math.floor(self.playing_ticks * self.rules.max_contract_duration_fraction)))

    def sign_contract(self, team_id: int, store_id: int, supplier_id: int,
                       quantity_per_tick: int, offered_price: int, duration_ticks: int) -> Optional[int]:
        if self.phase != PLAYING:
            return None
        if not self._owns(team_id, store_id):
            return None
        if type(supplier_id) is not int or not 0 <= supplier_id < len(self.map.suppliers):
            return None
        if any(type(x) is not int for x in (quantity_per_tick, offered_price, duration_ticks)):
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
        if cost > team.balance or len(team.contracts) >= self.rules.max_contracts_per_team:
            return None
        if sum(c.status in ("QUEUED", "ACTIVE") for c in team.contracts.values()) >= self.rules.max_live_contracts_per_team:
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
        if team_id not in self.teams or self.teams[team_id].disqualified:
            return None
        team = self.teams[team_id]
        contract = team.contracts.get(contract_id)
        if contract is None or contract.status not in ("QUEUED", "ACTIVE"):
            return None
        refund = contract.cancellation_value(self.tick, self.rules.contract_cancel_penalty_percent)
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
        all_contracts = sorted((c for team in self.teams.values() for c in team.contracts.values()), key=lambda c: c.id)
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
                customers = java_round(zone.population * self.store_rating[sid] / total_rating)
                max_demand = java_round(customers * self.rules.demand_per_customer)
                price = self.store_price[sid]
                frac = max(0.0, 1 - price / self._reservation_price) if price > 0 else 1.0
                willing = java_round(max_demand * frac)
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
            available = min(stock, total_willing)
            numerators = {zid: available * w for zid, w in zone_willing.items()}
            alloc = {zid: n // total_willing for zid, n in numerators.items()}
            remainder = available - sum(alloc.values())
            order = sorted(store.zone_ids, key=lambda zid: (-(numerators[zid] % total_willing), zid))
            for zid in order[:remainder]:
                alloc[zid] += 1
            total_sold = 0
            for zid in store.zone_ids:
                sold = min(zone_willing[zid], alloc[zid])
                sold_by_store_zone[(sid, zid)] = sold
                total_sold += sold
                self.teams[self.store_owner[sid]].balance += sold * self.store_price[sid]
                self.teams[self.store_owner[sid]].total_revenue += sold * self.store_price[sid]
            self.store_stock[sid] -= total_sold

        # 6. re-rate.
        zone_average = {}
        for zone in self.map.zones:
            zone_sold_value = sum(
                sold_by_store_zone.get((sid, zone.id), 0) * self.store_price[sid] for sid in zone.store_ids
            )
            zone_sold_units = sum(sold_by_store_zone.get((sid, zone.id), 0) for sid in zone.store_ids)
            sellers = sum(1 for sid in zone.store_ids if sold_by_store_zone.get((sid, zone.id), 0) > 0)
            zone_avg_price = zone_sold_value / zone_sold_units if zone_sold_units > 0 else 0.0
            zone_average[zone.id] = zone_avg_price if sellers >= 2 else 0.0

        for sid, store in enumerate(self.map.stores):
            if self.store_owner[sid] == -1:
                continue
            willing_total = sum(willing_by_store_zone.get((sid, zid), 0) for zid in store.zone_ids)
            sold_total = sum(sold_by_store_zone.get((sid, zid), 0) for zid in store.zone_ids)
            fulfillment_adj = 0.0
            if willing_total > 0:
                gap = sold_total / willing_total - self.rules.fulfillment_target
                scale = self.rules.fulfillment_reward_scale if gap >= 0 else self.rules.stockout_penalty_scale
                fulfillment_adj = gap * scale
            price_adj = 0.0
            if sold_total > 0:
                acc = 0.0
                for zid in store.zone_ids:
                    zone_avg = zone_average[zid]
                    units = sold_by_store_zone.get((sid, zid), 0)
                    if zone_avg > 0 and units > 0:
                        delta = (zone_avg - self.store_price[sid]) / zone_avg * self.rules.rating_delta_scale
                        acc += (units / sold_total) * delta
                price_adj = acc
            new_rating = self.store_rating[sid] + fulfillment_adj + price_adj
            self.store_rating[sid] = max(self.rules.min_rating, min(self.rules.max_rating, new_rating))

        # 7. score + finish.
        self.public_memory.observe_tick(self.teams, self.map.suppliers,
                                        self.supplier_used_capacity)
        if self.tick >= self.playing_ticks:
            self.phase = FINISHED

    # ------------------------------------------------------------------- score

    def _owns(self, team_id, store_id):
        return (team_id in self.teams and not self.teams[team_id].disqualified
                and type(store_id) is int and 0 <= store_id < len(self.store_owner)
                and self.store_owner[store_id] == team_id)

    def classification(self, team_id):
        team = self.teams[team_id]
        if team.disqualified:
            return "DSQ"
        if team.owned_stores:
            return None
        return "DNQ" if team.identified else "DNS"

    def net_worth(self, team_id: int) -> int:
        """Score formula from docs/GAME_MANUAL.md "The Goal"."""
        team = self.teams[team_id]
        inventory_value = sum(
            self.store_stock[sid] * self._min_supplier_price for sid in team.owned_stores
        )
        contracts_value = sum(c.cancellation_value(self.tick, self.rules.contract_cancel_penalty_percent) for c in team.contracts.values())
        return team.balance + inventory_value + contracts_value
