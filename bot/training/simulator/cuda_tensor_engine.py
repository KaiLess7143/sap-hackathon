"""GPU-resident batched economic tick core for SpiceRush.

This prototype batches PLAYING ticks for independent games. Auction decisions,
strategy actions, transport and public observations still use the CPU Engine.
Build an Engine batch once with :meth:`from_engines`, call :meth:`step_tick`
repeatedly without moving state to the host, and use :meth:`write_back` only at
episode boundaries or in differential parity checks.

Run the deterministic parity scenario with:
``python -m bot.training.simulator.cuda_tensor_engine --self-check``
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import torch

from .engine import FINISHED, PLAYING, Contract, Engine
from .map_loader import GameMap
from .rules import GameRules

_STATUS = {"QUEUED": 1, "ACTIVE": 2, "EXPIRED": 3, "CANCELLED": 4}
_STATUS_NAME = {value: key for key, value in _STATUS.items()}


def _tensor(value, device, dtype=None):
    return torch.as_tensor(value, dtype=dtype, device=device)


def _map_signature(game_map: GameMap):
    return (
        tuple((z.id, z.population, tuple(z.store_ids)) for z in game_map.zones),
        tuple((s.id, s.shelf_capacity, tuple(s.zone_ids)) for s in game_map.stores),
        tuple((s.id, s.price_per_unit, s.capacity_per_tick) for s in game_map.suppliers),
    )


@dataclass
class CudaTensorEngine:
    """Batched economic state. Leading dimension indexes independent games."""

    game_map: GameMap
    rules: GameRules
    device: torch.device
    team_ids: tuple[int, ...]
    playing_ticks: int
    tick: torch.Tensor
    balance: torch.Tensor
    total_revenue: torch.Tensor
    store_owner: torch.Tensor
    store_rating: torch.Tensor
    store_price: torch.Tensor
    store_stock: torch.Tensor
    supplier_used_capacity: torch.Tensor
    contract_id: torch.Tensor
    contract_status: torch.Tensor
    contract_supplier: torch.Tensor
    contract_store: torch.Tensor
    contract_qty: torch.Tensor
    contract_price: torch.Tensor
    contract_duration: torch.Tensor
    contract_submitted: torch.Tensor
    contract_start: torch.Tensor
    contract_end: torch.Tensor
    next_contract_id: torch.Tensor
    contract_count: torch.Tensor
    starting_balance: int
    _map_zs: torch.Tensor
    _store_z: torch.Tensor
    _zone_population: torch.Tensor
    _shelf_capacity: torch.Tensor
    _supplier_price: torch.Tensor
    _supplier_capacity: torch.Tensor
    _reservation_price: float
    _min_supplier_price: int
    _strongbot_slots_reserved: bool = False

    @classmethod
    def from_engines(cls, engines: Sequence[Engine], device: str | torch.device = "cuda"):
        if not engines:
            raise ValueError("at least one Engine is required")
        dev = torch.device(device)
        if dev.type == "cuda" and not torch.cuda.is_available():
            raise RuntimeError("CUDA was requested but torch.cuda.is_available() is false")
        first = engines[0]
        if first.phase != PLAYING:
            raise ValueError("all source Engines must already be in PLAYING")
        signature = _map_signature(first.map)
        team_ids = tuple(sorted(first.teams))
        for engine in engines:
            if engine.phase != PLAYING:
                raise ValueError("all source Engines must already be in PLAYING")
            if _map_signature(engine.map) != signature:
                raise ValueError("all Engines in a batch must use the same map")
            if tuple(sorted(engine.teams)) != team_ids:
                raise ValueError("all Engines in a batch must use identical team IDs")
            if engine.playing_ticks != first.playing_ticks or engine.tick != first.tick:
                raise ValueError("batch Engines must share playing_ticks and current tick")
            if engine.rules != first.rules or engine.starting_balance != first.starting_balance:
                raise ValueError("batch Engines must share rules and starting balance")

        b, t = len(engines), len(team_ids)
        s, z, q = len(first.map.stores), len(first.map.zones), len(first.map.suppliers)
        max_contracts = max(1, max(len(team.contracts) for e in engines for team in e.teams.values()))
        long = torch.int64
        def pack(fn, dtype=long):
            return _tensor([fn(e) for e in engines], dev, dtype)

        zone_store = [[0] * s for _ in range(z)]
        store_zone = [[0] * z for _ in range(s)]
        for zone in first.map.zones:
            for sid in zone.store_ids:
                zone_store[zone.id][sid] = 1
        for store in first.map.stores:
            for zid in store.zone_ids:
                store_zone[store.id][zid] = 1

        contract_fields = {name: [] for name in (
            "id", "status", "supplier_id", "store_id", "quantity_per_tick",
            "offered_price", "duration_ticks", "submitted_tick", "start_tick", "end_tick")}
        for engine in engines:
            per_field = {name: [] for name in contract_fields}
            for team_id in team_ids:
                contracts = list(engine.teams[team_id].contracts.values())
                for name in per_field:
                    values = []
                    for c in contracts:
                        if name == "status":
                            values.append(_STATUS.get(c.status, 0))
                        else:
                            value = getattr(c, name)
                            values.append(-1 if value is None else value)
                    values.extend([0] * (max_contracts - len(values)))
                    per_field[name].append(values)
            for name in per_field:
                contract_fields[name].append(per_field[name])

        def contract_tensor(name):
            return _tensor(contract_fields[name], dev, long)

        return cls(
            game_map=first.map, rules=first.rules, device=dev, team_ids=team_ids,
            playing_ticks=first.playing_ticks,
            tick=pack(lambda e: e.tick),
            balance=pack(lambda e: [e.teams[i].balance for i in team_ids]),
            total_revenue=pack(lambda e: [e.teams[i].total_revenue for i in team_ids]),
            store_owner=pack(lambda e: e.store_owner),
            store_rating=pack(lambda e: e.store_rating, torch.float64),
            store_price=pack(lambda e: e.store_price),
            store_stock=pack(lambda e: e.store_stock),
            supplier_used_capacity=pack(lambda e: e.supplier_used_capacity),
            contract_id=contract_tensor("id"), contract_status=contract_tensor("status"),
            contract_supplier=contract_tensor("supplier_id"), contract_store=contract_tensor("store_id"),
            contract_qty=contract_tensor("quantity_per_tick"), contract_price=contract_tensor("offered_price"),
            contract_duration=contract_tensor("duration_ticks"), contract_submitted=contract_tensor("submitted_tick"),
            contract_start=contract_tensor("start_tick"), contract_end=contract_tensor("end_tick"),
            next_contract_id=pack(lambda e: e._next_contract_id),
            contract_count=pack(lambda e: [len(e.teams[i].contracts) for i in team_ids]),
            starting_balance=first.starting_balance,
            _map_zs=_tensor(zone_store, dev, torch.bool), _store_z=_tensor(store_zone, dev, torch.bool),
            _zone_population=_tensor([z.population for z in first.map.zones], dev, torch.float64),
            _shelf_capacity=_tensor([s.shelf_capacity for s in first.map.stores], dev, long),
            _supplier_price=_tensor([s.price_per_unit for s in first.map.suppliers], dev, long),
            _supplier_capacity=_tensor([s.capacity_per_tick for s in first.map.suppliers], dev, long),
            _reservation_price=first._reservation_price,
            _min_supplier_price=first._min_supplier_price,
        )

    @property
    def batch_size(self) -> int:
        return self.tick.shape[0]

    @property
    def num_teams(self) -> int:
        return len(self.team_ids)

    def _greedy_activate_queued(self, now: torch.Tensor) -> None:
        """Activate queued contracts in price-descending, contract-ID order.

        This uses one scalar count read per tick for the ordered first-fit
        loop, avoiding a scan of all historical slots when few are queued.
        """
        queued = self.contract_status == _STATUS["QUEUED"]
        b, t, c = self.contract_id.shape
        flat_queued = queued.reshape(b, t * c)
        count = int(flat_queued.sum(dim=1).max().item())
        if count == 0:
            return
        # Stable lexicographic sort: first ID ascending, then offer descending.
        price = self.contract_price.reshape(b, -1)
        cid = self.contract_id.reshape(b, -1)
        key_id = torch.argsort(torch.where(flat_queued, cid, torch.iinfo(torch.int64).max), dim=1, stable=True)
        id_sorted_price = torch.gather(price, 1, key_id)
        id_sorted_queue = torch.gather(flat_queued, 1, key_id)
        key_price = torch.argsort(torch.where(id_sorted_queue, -id_sorted_price,
                                               torch.iinfo(torch.int64).max), dim=1, stable=True)
        order = torch.gather(key_id, 1, key_price)
        supplier_used = self.supplier_used_capacity.clone()
        flat_status = self.contract_status.reshape(b, -1)
        flat_supplier = self.contract_supplier.reshape(b, -1)
        flat_qty = self.contract_qty.reshape(b, -1)
        flat_start = self.contract_start.reshape(b, -1)
        for rank in range(count):
            idx = order[:, rank]
            batch_idx = torch.arange(b, device=self.device)
            is_queued = flat_status[batch_idx, idx] == _STATUS["QUEUED"]
            supplier = flat_supplier[batch_idx, idx].clamp(0, len(self.game_map.suppliers) - 1)
            qty = flat_qty[batch_idx, idx]
            free = self._supplier_capacity[supplier] - supplier_used[batch_idx, supplier]
            activate = is_queued & (qty <= free)
            flat_status[batch_idx, idx] = torch.where(activate, _STATUS["ACTIVE"], flat_status[batch_idx, idx])
            flat_start[batch_idx, idx] = torch.where(activate, now, flat_start[batch_idx, idx])
            supplier_used[batch_idx, supplier] += torch.where(activate, qty, torch.zeros_like(qty))
        self.supplier_used_capacity = supplier_used

    def ensure_contract_slots(self, capacity: int) -> None:
        """Grow contract-history tensors only when a new slot is required."""
        current = self.contract_id.shape[2]
        if capacity <= current:
            return
        if capacity > self.rules.max_contracts_per_team:
            raise ValueError("contract slot request exceeds max_contracts_per_team")
        b, t = self.batch_size, self.num_teams
        grow = capacity - current
        def append_zeros(tensor, fill=0):
            pad = torch.full((b, t, grow), fill, dtype=tensor.dtype, device=self.device)
            return torch.cat((tensor, pad), dim=2)
        self.contract_id = append_zeros(self.contract_id)
        self.contract_status = append_zeros(self.contract_status)
        self.contract_supplier = append_zeros(self.contract_supplier)
        self.contract_store = append_zeros(self.contract_store)
        self.contract_qty = append_zeros(self.contract_qty)
        self.contract_price = append_zeros(self.contract_price)
        self.contract_duration = append_zeros(self.contract_duration)
        self.contract_submitted = append_zeros(self.contract_submitted)
        self.contract_start = append_zeros(self.contract_start, -1)
        self.contract_end = append_zeros(self.contract_end)

    def reserve_strongbot_contract_slots(self) -> None:
        """Reserve a safe whole-episode bound once for StrongBot renewals."""
        if self._strongbot_slots_reserved:
            return
        import math
        max_duration = max(1, min(self.playing_ticks,
                                  math.floor(self.playing_ticks * self.rules.max_contract_duration_fraction)))
        if max_duration < 2:
            extra = 0
        else:
            renewals_per_store = max(1, math.ceil(max(0, self.playing_ticks - 2) / (max_duration - 1)))
            extra = renewals_per_store * self.rules.auction_max_stores_per_team
        self.ensure_contract_slots(min(self.rules.max_contracts_per_team,
                                       self.contract_id.shape[2] + extra))
        self._strongbot_slots_reserved = True

    def append_contracts(self, batch_idx, team_idx, store_ids, supplier_ids,
                         quantities, offered_prices, durations, valid_mask, *,
                         validate: bool = True, capacity_preallocated: bool = False):
        """Append accepted contracts in a stable, caller-supplied action order.

        All arguments are equal-length vectors. Rows must be grouped by batch,
        then ordered by action/team order and owned-store slot. `team_idx` is
        the axis index (0..T-1). `valid_mask` allows padded candidate rows.
        IDs are assigned in input order within each game; entries are appended
        to each team's history slots. State stays on the selected device except
        for one scalar capacity check when accepted contracts need new slots.
        """
        vectors = [
            _tensor(batch_idx, self.device, torch.int64).reshape(-1),
            _tensor(team_idx, self.device, torch.int64).reshape(-1),
            _tensor(store_ids, self.device, torch.int64).reshape(-1),
            _tensor(supplier_ids, self.device, torch.int64).reshape(-1),
            _tensor(quantities, self.device, torch.int64).reshape(-1),
            _tensor(offered_prices, self.device, torch.int64).reshape(-1),
            _tensor(durations, self.device, torch.int64).reshape(-1),
            _tensor(valid_mask, self.device, torch.bool).reshape(-1),
        ]
        batch, team, store, supplier, qty, price, duration, valid = vectors
        k = valid.numel()
        if any(value.numel() != k for value in vectors[:-1]):
            raise ValueError("append_contracts inputs must all have equal flattened lengths")
        if k == 0 or (validate and not bool(valid.any())):
            return torch.zeros_like(batch)
        safe_b = batch.clamp(0, self.batch_size - 1)
        safe_t = team.clamp(0, self.num_teams - 1)
        safe_s = store.clamp(0, len(self.game_map.stores) - 1)
        safe_q = supplier.clamp(0, len(self.game_map.suppliers) - 1)
        bad_index = ((batch < 0) | (batch >= self.batch_size) |
                     (team < 0) | (team >= self.num_teams) |
                     (store < 0) | (store >= len(self.game_map.stores)) |
                     (supplier < 0) | (supplier >= len(self.game_map.suppliers)))
        if validate and bool((valid & bad_index).any()):
            raise ValueError("valid contract row has an out-of-range index")

        # Rank accepted rows within each batch/team. Stable grouping preserves
        # the caller's action order among multiple stores for one team.
        group = safe_b * self.num_teams + safe_t
        group_order = torch.argsort(group, stable=True)
        sorted_group = group[group_order]
        sorted_valid = valid[group_order].to(torch.int64)
        positions = torch.arange(k, device=self.device, dtype=torch.int64)
        boundary = torch.ones(k, dtype=torch.bool, device=self.device)
        if k > 1:
            boundary[1:] = sorted_group[1:] != sorted_group[:-1]
        cumulative = sorted_valid.cumsum(0)
        group_base = torch.where(boundary, cumulative - sorted_valid, 0).cummax(0).values
        group_prefix = cumulative - group_base
        rank_sorted = group_prefix - sorted_valid
        team_rank = torch.empty_like(rank_sorted)
        team_rank.scatter_(0, group_order, rank_sorted)
        slot = self.contract_count[safe_b, safe_t] + team_rank

        # IDs are allocated in exact input order, independently per batch.
        batch_boundary = torch.ones(k, dtype=torch.bool, device=self.device)
        if k > 1:
            batch_boundary[1:] = safe_b[1:] != safe_b[:-1]
        valid_i64 = valid.to(torch.int64)
        id_cumsum = valid_i64.cumsum(0)
        batch_base = torch.where(batch_boundary, id_cumsum - valid_i64, 0).cummax(0).values
        id_rank = id_cumsum - batch_base - valid_i64
        assigned_id = torch.where(valid, self.next_contract_id[safe_b] + id_rank, 0)

        if validate:
            active_live = ((self.contract_status == _STATUS["ACTIVE"]) |
                           (self.contract_status == _STATUS["QUEUED"])).sum(dim=2)
            # group_prefix is in sorted group order; team_rank was scattered
            # back to caller/action order above. Eligibility rows use that order.
            live_rank = team_rank + valid_i64
            prior_live = active_live[safe_b, safe_t]
            hist_count = self.contract_count[safe_b, safe_t] + live_rank
            bad_history = valid & (hist_count > self.rules.max_contracts_per_team)
            bad_live = valid & (prior_live + live_rank > self.rules.max_live_contracts_per_team)
            cost = price * qty * duration
            sorted_cost = (cost * valid_i64)[group_order]
            cost_cumsum = sorted_cost.cumsum(0)
            group_cost_base = torch.where(boundary, cost_cumsum - sorted_cost, 0).cummax(0).values
            group_cost = cost_cumsum - group_cost_base
            prior_cost = torch.empty_like(group_cost)
            prior_cost.scatter_(0, group_order, group_cost - sorted_cost)
            bad_balance = valid & (prior_cost + cost > self.balance[safe_b, safe_t])
            bad_terms = valid & ((qty > self._supplier_capacity[safe_q]) |
                                 (price < self._supplier_price[safe_q]) |
                                 (duration > max(1, int(self.playing_ticks * self.rules.max_contract_duration_fraction))))
            team_ids = torch.tensor(self.team_ids, device=self.device, dtype=torch.int64)
            bad_owner = valid & (self.store_owner[safe_b, safe_s] != team_ids[safe_t])
            bad_limits = bad_history | bad_live | bad_balance | bad_terms | bad_owner
            if bool(bad_limits.any()):
                row = int(torch.nonzero(bad_limits, as_tuple=False)[0, 0].item())
                reasons = [name for name, mask in (("history", bad_history), ("live", bad_live),
                                                    ("balance", bad_balance), ("contract_values", bad_terms),
                                                    ("ownership", bad_owner)) if bool(mask[row].item())]
                raise ValueError(
                    "accepted contract row violates " + ",".join(reasons) +
                    f" (row={row}, batch={int(safe_b[row].item())}, team_axis={int(safe_t[row].item())},"
                    f" store={int(safe_s[row].item())}, supplier={int(safe_q[row].item())},"
                    f" cost={int(cost[row].item())}, prior_cost={int(prior_cost[row].item())},"
                    f" balance={int(self.balance[safe_b[row], safe_t[row]].item())},"
                    f" hist={int(hist_count[row].item())}/{self.rules.max_contracts_per_team},"
                    f" live={int(prior_live[row].item())}+{int(live_rank[row].item())}/"
                    f"{self.rules.max_live_contracts_per_team})")
        if not capacity_preallocated:
            needed = int(torch.where(valid, slot + 1, 0).max().item())
            self.ensure_contract_slots(needed)
        capacity = self.contract_id.shape[2]
        flat_slot = (safe_b * (self.num_teams * capacity) + safe_t * capacity +
                     slot.clamp(0, capacity - 1))
        def add_to(tensor, values):
            tensor.reshape(-1).scatter_add_(0, flat_slot, values * valid_i64)
        add_to(self.contract_id, assigned_id)
        add_to(self.contract_status, torch.full_like(assigned_id, _STATUS["QUEUED"]))
        add_to(self.contract_supplier, safe_q)
        add_to(self.contract_store, safe_s)
        add_to(self.contract_qty, qty)
        add_to(self.contract_price, price)
        add_to(self.contract_duration, duration)
        add_to(self.contract_submitted, self.tick[safe_b])
        add_to(self.contract_start, torch.full_like(assigned_id, -1))
        add_to(self.contract_end, self.tick[safe_b] + duration)
        self.balance.reshape(-1).scatter_add_(0, safe_b * self.num_teams + safe_t,
                                              -cost * valid_i64)
        self.contract_count.reshape(-1).scatter_add_(0, safe_b * self.num_teams + safe_t,
                                                      valid_i64)
        self.next_contract_id.scatter_add_(0, safe_b, valid_i64)
        return assigned_id

    def step_tick(self) -> None:
        """Advance each batched game by one economic tick on the selected GPU."""
        now = self.tick + 1
        b, team_count, contract_count = self.contract_status.shape
        # 1. Deliver active contract quantities; aggregate deliveries per store,
        # then cap once by shelf space (equivalent for nonnegative deliveries).
        active = (self.contract_status == _STATUS["ACTIVE"])
        delivers = active & (self.contract_start < now[:, None, None]) & (self.contract_end >= now[:, None, None])
        ids = self.contract_store.reshape(b, -1).clamp(0, len(self.game_map.stores) - 1)
        qty = (self.contract_qty * delivers).reshape(b, -1)
        delivery = torch.zeros_like(self.store_stock)
        delivery.scatter_add_(1, ids, qty)
        self.store_stock = torch.minimum(self._shelf_capacity, self.store_stock + delivery)

        # 2. Expire queued contracts before activation, matching Engine order.
        queued_expired = ((self.contract_status == _STATUS["QUEUED"]) &
                          (now[:, None, None] >= self.contract_end))
        self.contract_status = torch.where(queued_expired, _STATUS["EXPIRED"], self.contract_status)
        self._greedy_activate_queued(now)

        # 3. Deliveries at endTick happen before ACTIVE contracts expire.
        active_expired = ((self.contract_status == _STATUS["ACTIVE"]) &
                          (now[:, None, None] >= self.contract_end))
        released = (self.contract_qty * active_expired).sum(dim=1)
        released_by_supplier = torch.zeros_like(self.supplier_used_capacity)
        contract_supplier = self.contract_supplier.clamp(0, len(self.game_map.suppliers) - 1)
        released_by_supplier.scatter_add_(1, contract_supplier.reshape(b, -1),
                                          (self.contract_qty * active_expired).reshape(b, -1))
        self.supplier_used_capacity -= released_by_supplier
        self.contract_status = torch.where(active_expired, _STATUS["EXPIRED"], self.contract_status)

        # 4. Customer demand. Float64 + floor(x + .5) mirrors Java Math.round.
        owned = self.store_owner >= 0
        eligible_rating = self.store_rating * owned
        # [B,Z] total rating of owned stores connected to each zone.
        zone_total_rating = torch.einsum("bs,zs->bz", eligible_rating, self._map_zs.to(torch.float64))
        denom = zone_total_rating[:, None, :].clamp_min(1e-300)
        customer_raw = (self._zone_population[None, None, :] *
                        self.store_rating[:, :, None] / denom)
        customers = torch.floor(customer_raw + 0.5).to(torch.int64)
        customers = torch.where((zone_total_rating[:, None, :] > 0) &
                                self._store_z[None, :, :] & owned[:, :, None], customers, 0)
        max_demand = torch.floor(customers.to(torch.float64) * self.rules.demand_per_customer + 0.5).to(torch.int64)
        price = self.store_price.to(torch.float64)
        frac = torch.clamp(1.0 - price[:, :, None] / self._reservation_price, min=0.0)
        frac = torch.where(self.store_price[:, :, None] > 0, frac, 1.0)
        willing = torch.floor(max_demand.to(torch.float64) * frac + 0.5).to(torch.int64)

        # 5. Largest-remainder shared stock allocation, tie -> lower zone ID.
        willing_total = willing.sum(dim=2)
        available = torch.minimum(self.store_stock, willing_total)
        total_safe = willing_total.clamp_min(1)
        numerators = available[:, :, None] * willing
        alloc = numerators // total_safe[:, :, None]
        remainder = available - alloc.sum(dim=2)
        rem = numerators % total_safe[:, :, None]
        rem = torch.where(self._store_z[None, :, :], rem, -1)
        order = torch.argsort(rem, dim=2, descending=True, stable=True)
        rank = torch.empty_like(order)
        ordinal = torch.arange(rem.shape[2], device=self.device).view(1, 1, -1).expand_as(order)
        rank.scatter_(2, order, ordinal)
        extra = (rank < remainder[:, :, None]) & self._store_z[None, :, :]
        alloc += extra.to(torch.int64)
        sold = torch.minimum(willing, alloc)
        sold = torch.where(owned[:, :, None], sold, 0)
        sold_total = sold.sum(dim=2)
        self.store_stock -= sold_total

        # Revenue credited to the owning teams; DNQ stores cannot sell.
        sale_value = sold * self.store_price[:, :, None]
        by_store_revenue = sale_value.sum(dim=2)
        safe_owner = self.store_owner.clamp_min(0)
        revenue = torch.zeros_like(self.balance)
        revenue.scatter_add_(1, safe_owner, by_store_revenue)
        self.balance += revenue
        self.total_revenue += revenue

        # 6. Re-rate stores from sales in this tick.
        zone_sold_units = torch.einsum("bsz,zs->bz", sold.to(torch.float64), self._map_zs.to(torch.float64))
        zone_sold_value = torch.einsum("bsz,bs,zs->bz", sold.to(torch.float64),
                                       self.store_price.to(torch.float64), self._map_zs.to(torch.float64))
        sellers = torch.einsum("bsz,zs->bz", (sold > 0).to(torch.float64), self._map_zs.to(torch.float64))
        zone_avg = zone_sold_value / zone_sold_units.clamp_min(1.0)
        zone_avg = torch.where(sellers >= 2, zone_avg, 0.0)

        willing_sum = willing.sum(dim=2)
        fulfillment = sold_total.to(torch.float64) / willing_sum.clamp_min(1).to(torch.float64)
        gap = fulfillment - self.rules.fulfillment_target
        scale = torch.where(gap >= 0, self.rules.fulfillment_reward_scale, self.rules.stockout_penalty_scale)
        fulfillment_adj = torch.where(willing_sum > 0, gap * scale, 0.0)
        delta = ((zone_avg[:, None, :] - self.store_price.to(torch.float64)[:, :, None]) /
                 zone_avg[:, None, :].clamp_min(1e-300) * self.rules.rating_delta_scale)
        price_terms = torch.where((zone_avg[:, None, :] > 0) & (sold > 0),
                                  sold.to(torch.float64) * delta, 0.0)
        price_adj = price_terms.sum(dim=2) / sold_total.clamp_min(1).to(torch.float64)
        price_adj = torch.where(sold_total > 0, price_adj, 0.0)
        updated = self.store_rating + fulfillment_adj + price_adj
        updated = torch.clamp(updated, self.rules.min_rating, self.rules.max_rating)
        self.store_rating = torch.where(owned, updated, self.store_rating)

        self.tick = now

    def net_worth(self) -> torch.Tensor:
        """Return `[batch, teams]` net worth including stock and cancellable contracts."""
        b, t, c = self.contract_status.shape
        stock_value = torch.zeros_like(self.balance)
        stock_value.scatter_add_(1, self.store_owner.clamp_min(0),
                                 self.store_stock * self._min_supplier_price * (self.store_owner >= 0))
        queued = self.contract_status == _STATUS["QUEUED"]
        active = self.contract_status == _STATUS["ACTIVE"]
        queued_remaining = self.contract_duration
        active_remaining = (self.contract_duration -
                            (self.tick[:, None, None] - self.contract_start)).clamp_min(0)
        remaining = torch.where(queued, queued_remaining, torch.where(active, active_remaining, 0))
        raw = self.contract_price * self.contract_qty * remaining
        penalty = raw * self.rules.contract_cancel_penalty_percent // 100
        contract_value = (raw - penalty).clamp_min(0)
        contract_value = torch.minimum(contract_value,
                                       self.contract_price * self.contract_qty * self.contract_duration)
        by_team = contract_value.sum(dim=2)
        return self.balance + stock_value + by_team

    def qualification(self) -> torch.Tensor:
        """Boolean `[batch, teams]`; this prototype has no DSQ action path."""
        owned = torch.zeros((self.batch_size, self.num_teams), dtype=torch.bool, device=self.device)
        for team_index, team_id in enumerate(self.team_ids):
            owned[:, team_index] = (self.store_owner == team_id).any(dim=1)
        return owned

    def write_back(self, engines: Sequence[Engine], *, sync_public_memory: bool = False) -> None:
        """Copy GPU state to matching CPU Engines (debug/test/episode boundary).

        `sync_public_memory=True` advances each Engine's public memory from the
        copied balances and supplier loads. It is intentionally opt-in because
        it synchronizes CUDA with the host.
        """
        if len(engines) != self.batch_size:
            raise ValueError("Engine count must equal the tensor batch size")
        names = ("tick", "balance", "total_revenue", "store_owner", "store_rating",
                 "store_price", "store_stock", "supplier_used_capacity", "contract_id",
                 "contract_status", "contract_supplier", "contract_store", "contract_qty",
                 "contract_price", "contract_duration", "contract_submitted", "contract_start",
                 "contract_end", "next_contract_id")
        arrays = {name: getattr(self, name).detach().cpu().tolist() for name in names}
        for bi, engine in enumerate(engines):
            engine.tick = int(arrays["tick"][bi])
            engine.phase = FINISHED if engine.tick >= engine.playing_ticks else PLAYING
            engine.store_owner = [int(x) for x in arrays["store_owner"][bi]]
            engine.store_rating = [float(x) for x in arrays["store_rating"][bi]]
            engine.store_price = [int(x) for x in arrays["store_price"][bi]]
            engine.store_stock = [int(x) for x in arrays["store_stock"][bi]]
            engine.supplier_used_capacity = [int(x) for x in arrays["supplier_used_capacity"][bi]]
            for team_index, team_id in enumerate(self.team_ids):
                team = engine.teams[team_id]
                team.balance = int(arrays["balance"][bi][team_index])
                team.total_revenue = int(arrays["total_revenue"][bi][team_index])
                team.owned_stores = {sid for sid, owner in enumerate(engine.store_owner) if owner == team_id}
                team.contracts.clear()
                for ci, cid in enumerate(arrays["contract_id"][bi][team_index]):
                    if cid <= 0:
                        continue
                    status_code = arrays["contract_status"][bi][team_index][ci]
                    contract = Contract(
                        id=int(cid), team_id=team_id,
                        supplier_id=int(arrays["contract_supplier"][bi][team_index][ci]),
                        store_id=int(arrays["contract_store"][bi][team_index][ci]),
                        quantity_per_tick=int(arrays["contract_qty"][bi][team_index][ci]),
                        offered_price=int(arrays["contract_price"][bi][team_index][ci]),
                        duration_ticks=int(arrays["contract_duration"][bi][team_index][ci]),
                        submitted_tick=int(arrays["contract_submitted"][bi][team_index][ci]),
                        status=_STATUS_NAME.get(status_code, "EXPIRED"),
                        start_tick=(None if arrays["contract_start"][bi][team_index][ci] < 0 else
                                    int(arrays["contract_start"][bi][team_index][ci])),
                        end_tick=int(arrays["contract_end"][bi][team_index][ci]),
                    )
                    team.contracts[contract.id] = contract
            engine._next_contract_id = int(arrays["next_contract_id"][bi])
            if sync_public_memory:
                engine.public_memory.observe_tick(engine.teams, engine.map.suppliers,
                                                  engine.supplier_used_capacity)


def _parity_fixture(seed: int, game_map: GameMap, rules: GameRules, ticks: int) -> Engine:
    import random
    scenario_rng = random.Random(seed ^ 0x5EED)
    engine = Engine(game_map, list(range(20)), playing_ticks=ticks,
                    rng=random.Random(seed), rules=rules)
    engine.phase = PLAYING
    for tid in range(20):
        sid = tid
        engine.store_owner[sid] = tid
        engine.teams[tid].owned_stores.add(sid)
        engine.store_rating[sid] = scenario_rng.uniform(0.5, 5.0)
        engine.store_price[sid] = scenario_rng.randint(10, 100)
        engine.store_stock[sid] = scenario_rng.randint(0, game_map.stores[sid].shelf_capacity)
    # Active delivery and queued priority/capacity cases, including equal bids
    # to exercise stable contract-ID ordering.
    suppliers = game_map.suppliers
    q0 = suppliers[0].capacity_per_tick
    active_qty = min(300, q0 // 2)
    fixtures = [
        (0, 0, 0, active_qty, suppliers[0].price_per_unit + 1, min(7, ticks), True),
        # This higher offer cannot fit beside the active load, so it must be
        # skipped while later smaller requests still activate.
        (1, 1, 0, min(q0, active_qty + 20), suppliers[0].price_per_unit + 5, min(6, ticks), False),
        (2, 2, 0, min(200, max(1, q0 - active_qty)), suppliers[0].price_per_unit + 5,
         min(5, ticks), False),
        (4, 4, 0, min(60, max(1, q0 - active_qty)), suppliers[0].price_per_unit + 5,
         min(4, ticks), False),
        (3, 3, min(1, len(suppliers) - 1), 9,
         suppliers[min(1, len(suppliers)-1)].price_per_unit, min(4, ticks), True),
    ]
    for tid, sid, supplier_id, qty, offered, duration, is_active in fixtures:
        cost = offered * qty * duration
        engine.teams[tid].balance -= cost
        c = Contract(
            id=engine._next_contract_id, team_id=tid, supplier_id=supplier_id,
            store_id=sid, quantity_per_tick=qty, offered_price=offered,
            duration_ticks=duration, submitted_tick=0, end_tick=duration)
        if is_active:
            c.status = "ACTIVE"
            c.start_tick = 0
            engine.supplier_used_capacity[supplier_id] += qty
        engine.teams[tid].contracts[c.id] = c
        engine._next_contract_id += 1
    return engine


def run_self_check(device: str = "cuda", steps: int = 8) -> dict:
    """Run exact state-by-state differential checks against CPU Engine."""
    from .map_loader import load_map
    import copy
    game_map = load_map()
    rules = GameRules()
    cpu_engines = [_parity_fixture(seed, game_map, rules, steps)
                   for seed in (17, 29, 43, 59, 71, 83, 97, 109)]
    gpu_engines = [copy.deepcopy(e) for e in cpu_engines]
    tensor = CudaTensorEngine.from_engines(gpu_engines, device=device)
    max_rating_delta = 0.0
    for _ in range(steps):
        for engine in cpu_engines:
            engine.step_tick()
        tensor.step_tick()
        tensor.write_back(gpu_engines, sync_public_memory=True)
        for index, (cpu, gpu) in enumerate(zip(cpu_engines, gpu_engines)):
            def contracts_state(engine):
                return [[(c.id, c.team_id, c.supplier_id, c.store_id,
                          c.quantity_per_tick, c.offered_price, c.duration_ticks,
                          c.submitted_tick, c.status, c.start_tick, c.end_tick)
                         for c in engine.teams[t].contracts.values()]
                        for t in range(20)]

            def memory_state(engine):
                memory = engine.public_memory
                return (memory.bids, memory._seen_round_high, memory._prior_balance,
                        memory.balance_change,
                        [list(history) for history in memory.supplier_use])

            comparisons = {
                "tick": cpu.tick == gpu.tick,
                "phase": cpu.phase == gpu.phase,
                "balance": [cpu.teams[t].balance for t in range(20)] == [gpu.teams[t].balance for t in range(20)],
                "revenue": [cpu.teams[t].total_revenue for t in range(20)] == [gpu.teams[t].total_revenue for t in range(20)],
                "owners": cpu.store_owner == gpu.store_owner,
                "prices": cpu.store_price == gpu.store_price,
                "stock": cpu.store_stock == gpu.store_stock,
                "used_capacity": cpu.supplier_used_capacity == gpu.supplier_used_capacity,
                "owned_stores": [cpu.teams[t].owned_stores for t in range(20)] ==
                                [gpu.teams[t].owned_stores for t in range(20)],
                "contract_state": contracts_state(cpu) == contracts_state(gpu),
                "next_contract_id": cpu._next_contract_id == gpu._next_contract_id,
                "public_memory": memory_state(cpu) == memory_state(gpu),
                "net_worth": [cpu.net_worth(t) for t in range(20)] == [gpu.net_worth(t) for t in range(20)],
                "classification": [cpu.classification(t) for t in range(20)] ==
                                  [gpu.classification(t) for t in range(20)],
            }
            if not all(comparisons.values()):
                failed = [name for name, ok in comparisons.items() if not ok]
                raise AssertionError(f"parity mismatch at tick {cpu.tick}, batch row {index}: {failed}")
            rating_delta = max(abs(a - b) for a, b in zip(cpu.store_rating, gpu.store_rating))
            max_rating_delta = max(max_rating_delta, rating_delta)
            if rating_delta > 1e-6:
                raise AssertionError(f"rating drift >1e-6 at tick {cpu.tick}, batch row {index}")
    return {"device": str(tensor.device), "batch": tensor.batch_size, "teams": tensor.num_teams,
            "ticks_checked": steps, "max_rating_abs_delta": max_rating_delta,
            "integer_state_exact_each_tick": True, "result": "PASS"}


def _compare_final(cpu: Sequence[Engine], gpu: Sequence[Engine]) -> tuple[bool, float, list[str]]:
    max_rating_delta = 0.0
    mismatches = []
    for row, (left, right) in enumerate(zip(cpu, gpu)):
        checks = {
            "tick": left.tick == right.tick,
            "phase": left.phase == right.phase,
            "balances": [left.teams[t].balance for t in left.teams] ==
                        [right.teams[t].balance for t in right.teams],
            "revenue": [left.teams[t].total_revenue for t in left.teams] ==
                       [right.teams[t].total_revenue for t in right.teams],
            "owners": left.store_owner == right.store_owner,
            "prices": left.store_price == right.store_price,
            "stock": left.store_stock == right.store_stock,
            "supplier_capacity": left.supplier_used_capacity == right.supplier_used_capacity,
            "next_contract_id": left._next_contract_id == right._next_contract_id,
            "contracts": [[(c.id, c.team_id, c.supplier_id, c.store_id, c.quantity_per_tick,
                            c.offered_price, c.duration_ticks, c.submitted_tick, c.status,
                            c.start_tick, c.end_tick) for c in left.teams[t].contracts.values()]
                          for t in left.teams] ==
                         [[(c.id, c.team_id, c.supplier_id, c.store_id, c.quantity_per_tick,
                            c.offered_price, c.duration_ticks, c.submitted_tick, c.status,
                            c.start_tick, c.end_tick) for c in right.teams[t].contracts.values()]
                          for t in right.teams],
            "net_worth": [left.net_worth(t) for t in left.teams] ==
                         [right.net_worth(t) for t in right.teams],
            "qualification": [left.classification(t) for t in left.teams] ==
                             [right.classification(t) for t in right.teams],
        }
        delta = max(abs(a - b) for a, b in zip(left.store_rating, right.store_rating))
        max_rating_delta = max(max_rating_delta, delta)
        if delta > 1e-6:
            checks["rating_tolerance_1e-6"] = False
        if not all(checks.values()):
            mismatches.extend(f"row {row}: {name}" for name, ok in checks.items() if not ok)
    return not mismatches, max_rating_delta, mismatches


def run_benchmark(batch_size: int = 32, ticks: int = 500, seed: int = 20261206,
                  device: str = "cuda") -> dict:
    """Compare CPU reference ticks to resident CUDA ticks and one final copy."""
    import copy
    import time
    from .map_loader import load_map

    if batch_size < 1 or ticks < 1:
        raise ValueError("batch_size and ticks must be positive")
    game_map = load_map()
    rules = GameRules()
    cpu_engines = [_parity_fixture(seed + i, game_map, rules, ticks) for i in range(batch_size)]
    gpu_engines = [copy.deepcopy(e) for e in cpu_engines]

    cpu_start = time.perf_counter()
    for _ in range(ticks):
        for engine in cpu_engines:
            engine.step_tick()
    cpu_elapsed = time.perf_counter() - cpu_start

    dev = torch.device(device)
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)
        torch.cuda.reset_peak_memory_stats(dev)
    transfer_in_start = time.perf_counter()
    tensor = CudaTensorEngine.from_engines(gpu_engines, device=dev)
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)
    transfer_in_elapsed = time.perf_counter() - transfer_in_start

    tick_start = time.perf_counter()
    for _ in range(ticks):
        tensor.step_tick()
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)
    gpu_ticks_elapsed = time.perf_counter() - tick_start

    transfer_out_start = time.perf_counter()
    tensor.write_back(gpu_engines, sync_public_memory=False)
    if dev.type == "cuda":
        torch.cuda.synchronize(dev)
    transfer_out_elapsed = time.perf_counter() - transfer_out_start

    same, max_rating_delta, mismatches = _compare_final(cpu_engines, gpu_engines)
    total_gpu_elapsed = transfer_in_elapsed + gpu_ticks_elapsed + transfer_out_elapsed
    result = {
        "device": torch.cuda.get_device_name(dev) if dev.type == "cuda" else str(dev),
        "batch_size": batch_size, "teams": 20, "ticks": ticks,
        "cpu_tick_seconds": cpu_elapsed,
        "cpu_episodes_per_second": batch_size / cpu_elapsed if cpu_elapsed else 0.0,
        "cuda_host_to_device_and_pack_seconds": transfer_in_elapsed,
        "cuda_resident_tick_seconds": gpu_ticks_elapsed,
        "cuda_device_to_host_and_writeback_seconds": transfer_out_elapsed,
        "cuda_total_seconds": total_gpu_elapsed,
        "cuda_total_episodes_per_second": batch_size / total_gpu_elapsed if total_gpu_elapsed else 0.0,
        "cuda_resident_episodes_per_second": batch_size / gpu_ticks_elapsed if gpu_ticks_elapsed else 0.0,
        "end_state_parity": "PASS" if same else "FAIL",
        "max_rating_abs_delta": max_rating_delta,
        "parity_mismatches": mismatches,
        "public_memory_compared": False,
    }
    if dev.type == "cuda":
        result["peak_cuda_allocated_mb"] = torch.cuda.max_memory_allocated(dev) / (1024 ** 2)
        result["peak_cuda_reserved_mb"] = torch.cuda.max_memory_reserved(dev) / (1024 ** 2)
    if not same:
        raise AssertionError(f"end-state parity failed: {mismatches[:10]}")
    return result


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="CUDA economic tick parity and throughput tools")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-check", action="store_true")
    mode.add_argument("--benchmark", action="store_true")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--steps", type=int, default=8, help="tick count for --self-check")
    parser.add_argument("--batch-size", type=int, default=32, help="game batch for --benchmark")
    parser.add_argument("--ticks", type=int, default=500, help="tick count for --benchmark")
    parser.add_argument("--seed", type=int, default=20261206)
    args = parser.parse_args()
    started = __import__("time").perf_counter()
    result = (run_self_check(args.device, args.steps) if args.self_check else
              run_benchmark(args.batch_size, args.ticks, args.seed, args.device))
    result["elapsed_seconds"] = __import__("time").perf_counter() - started
    print(result)


if __name__ == "__main__":
    main()
