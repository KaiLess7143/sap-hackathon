"""Fixed-slot, batched contract lifecycle for the GPU simulator.

This module ports the tick-order portion of ``Engine.step_tick``. Contract
creation/cancellation policy actions and refunds remain reference-engine work
until those paths receive their own parity coverage.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch


EMPTY, QUEUED, ACTIVE, EXPIRED, CANCELLED = 0, 1, 2, 3, 4


@dataclass(frozen=True)
class ContractBatch:
    """Fixed capacity rows; ``ids == -1`` marks an unused slot."""

    ids: torch.Tensor             # [B, K], monotonically increasing per game
    team_ids: torch.Tensor
    store_ids: torch.Tensor
    supplier_ids: torch.Tensor
    quantities: torch.Tensor
    offered_prices: torch.Tensor
    submitted_ticks: torch.Tensor
    durations: torch.Tensor
    start_ticks: torch.Tensor
    end_ticks: torch.Tensor
    statuses: torch.Tensor        # int8, codes above

    @classmethod
    def empty(cls, batch: int, slots: int, device: str | torch.device = "cpu") -> "ContractBatch":
        if batch < 1 or slots < 1:
            raise ValueError("contract batch and slot capacity must be positive")
        device = torch.device(device)
        ids = torch.full((batch, slots), -1, dtype=torch.int64, device=device)
        ints = [torch.zeros_like(ids) for _ in range(9)]
        statuses = torch.zeros((batch, slots), dtype=torch.int8, device=device)
        return cls(ids, *ints, statuses)


def advance_contract_tick(
    contracts: ContractBatch,
    tick: int,
    stocks: torch.Tensor,
    shelf_capacity: torch.Tensor,
    supplier_capacity: torch.Tensor,
    used_capacity: torch.Tensor,
) -> dict[str, torch.Tensor | ContractBatch]:
    """Deliver active contracts, activate queued contracts, and expire them.

    The operation order matches `Engine.step_tick`: deliver contracts active
    before the tick; expire overdue queued contracts; consider remaining queued
    contracts by offered price descending then ID ascending against capacity
    still in use at that point; finally expire active contracts and release
    capacity. Contracts activated on this tick do not deliver until the next
    tick. Inputs have leading batch dimension and are not mutated.
    """
    if type(tick) is not int or tick < 1:
        raise ValueError("tick must be a positive integer")
    ids = contracts.ids
    if ids.ndim != 2 or contracts.statuses.shape != ids.shape:
        raise ValueError("contract fields must share [batch, slots] shape")
    batch, slots = ids.shape
    device = ids.device
    fields = (contracts.team_ids, contracts.store_ids, contracts.supplier_ids,
              contracts.quantities, contracts.offered_prices, contracts.submitted_ticks,
              contracts.durations, contracts.start_ticks, contracts.end_ticks,
              contracts.statuses, stocks, used_capacity)
    if any(field.device != device for field in fields):
        raise ValueError("contract and game state tensors must already share one device")
    if any(field.shape != ids.shape for field in fields[:9]) or contracts.statuses.shape != ids.shape:
        raise ValueError("contract tensors must share [batch, slots] shape")
    n_stores = shelf_capacity.numel()
    n_suppliers = supplier_capacity.numel()
    if shelf_capacity.device != device or supplier_capacity.device != device:
        raise ValueError("map capacity tensors must already share the contract device")
    if stocks.shape != (batch, n_stores) or used_capacity.shape != (batch, n_suppliers):
        raise ValueError("stock or supplier-capacity shape does not match batch/map")
    int_fields = (ids, contracts.team_ids, contracts.store_ids, contracts.supplier_ids,
                  contracts.quantities, contracts.offered_prices, contracts.submitted_ticks,
                  contracts.durations, contracts.start_ticks, contracts.end_ticks,
                  stocks, shelf_capacity, supplier_capacity, used_capacity)
    if any(field.dtype != torch.int64 for field in int_fields) or contracts.statuses.dtype != torch.int8:
        raise ValueError("contract, stock, and capacity counts must use int64; statuses use int8")

    status = contracts.statuses
    live = ids >= 0
    active_before = live & (status == ACTIVE)
    queued_before = live & (status == QUEUED)
    new_stock = stocks.clone()
    deliveries = torch.zeros_like(stocks)

    # The reference visits contracts by ID; earlier contracts consume shelf
    # space first when multiple active contracts deliver into the same store.
    id_order = torch.argsort(ids.masked_fill(~live, torch.iinfo(torch.int64).max), dim=1, stable=True)
    sorted_ids = ids.gather(1, id_order)
    sorted_store = contracts.store_ids.gather(1, id_order)
    sorted_qty = contracts.quantities.gather(1, id_order)
    sorted_active = active_before.gather(1, id_order) & (contracts.start_ticks.gather(1, id_order) < tick)
    sorted_active &= tick <= contracts.end_ticks.gather(1, id_order)
    for store_id in range(n_stores):
        is_delivery = sorted_active & (sorted_store == store_id) & (sorted_ids >= 0)
        ordered_qty = sorted_qty * is_delivery
        cumulative = ordered_qty.cumsum(dim=1)
        prior = cumulative - ordered_qty
        free = (shelf_capacity[store_id] - stocks[:, store_id]).clamp_min(0).unsqueeze(1)
        admitted = torch.minimum(ordered_qty, (free - prior).clamp_min(0))
        deliveries[:, store_id] = admitted.sum(dim=1)
    new_stock = torch.minimum(stocks + deliveries, shelf_capacity.unsqueeze(0))

    # Expire overdue QUEUED contracts before attempting any activation.
    status = torch.where(queued_before & (tick >= contracts.end_ticks), EXPIRED, status)
    queued = live & (status == QUEUED)

    # Stable two-key order: contract ID ascending, then offered price descending.
    by_id = torch.argsort(ids.masked_fill(~live, torch.iinfo(torch.int64).max), dim=1, stable=True)
    prices_by_id = contracts.offered_prices.gather(1, by_id)
    price_order = torch.argsort(prices_by_id, dim=1, descending=True, stable=True)
    activation_order = by_id.gather(1, price_order)
    supplier_sorted = contracts.supplier_ids.gather(1, activation_order)
    qty_sorted = contracts.quantities.gather(1, activation_order)
    queued_sorted = queued.gather(1, activation_order)
    to_activate_sorted = torch.zeros_like(queued_sorted)
    free_capacity = supplier_capacity.unsqueeze(0) - used_capacity
    for supplier_id in range(n_suppliers):
        candidate_qty = qty_sorted * queued_sorted * (supplier_sorted == supplier_id)
        cumulative = candidate_qty.cumsum(dim=1)
        fits = cumulative <= free_capacity[:, supplier_id].unsqueeze(1)
        to_activate_sorted |= queued_sorted & (supplier_sorted == supplier_id) & fits
    activated = torch.zeros_like(queued)
    activated.scatter_(1, activation_order, to_activate_sorted)

    status = torch.where(activated, ACTIVE, status)
    start_ticks = torch.where(activated, tick, contracts.start_ticks)
    added_capacity = torch.zeros_like(used_capacity)
    for supplier_id in range(n_suppliers):
        added_capacity[:, supplier_id] = (
            contracts.quantities * activated * (contracts.supplier_ids == supplier_id)
        ).sum(dim=1)
    used_after_activation = used_capacity + added_capacity

    active_after = live & (status == ACTIVE)
    ending = active_after & (tick >= contracts.end_ticks)
    status = torch.where(ending, EXPIRED, status)
    released_capacity = torch.zeros_like(used_capacity)
    for supplier_id in range(n_suppliers):
        released_capacity[:, supplier_id] = (
            contracts.quantities * ending * (contracts.supplier_ids == supplier_id)
        ).sum(dim=1)
    used_after = used_after_activation - released_capacity

    result_contracts = ContractBatch(
        ids=contracts.ids, team_ids=contracts.team_ids, store_ids=contracts.store_ids,
        supplier_ids=contracts.supplier_ids, quantities=contracts.quantities,
        offered_prices=contracts.offered_prices, submitted_ticks=contracts.submitted_ticks,
        durations=contracts.durations, start_ticks=start_ticks,
        end_ticks=contracts.end_ticks, statuses=status.to(torch.int8),
    )
    return {"contracts": result_contracts, "stocks": new_stock,
            "deliveries": deliveries, "used_capacity": used_after}


def cancel_contracts(
    contracts: ContractBatch,
    cancel_mask: torch.Tensor,
    tick: int,
    penalty_percent: int,
    balances: torch.Tensor,
    used_capacity: torch.Tensor,
    disqualified: torch.Tensor | None = None,
) -> dict[str, torch.Tensor | ContractBatch]:
    """Cancel selected ACTIVE/QUEUED contracts and refund their current value.

    Refund arithmetic uses integer floor exactly as `Contract.cancellation_value`.
    A disqualified owner cannot cancel, matching `Engine.cancel_contract`.
    """
    if type(tick) is not int or tick < 0 or type(penalty_percent) is not int or not 0 <= penalty_percent <= 100:
        raise ValueError("invalid tick or cancellation penalty")
    ids, status = contracts.ids, contracts.statuses
    batch, slots = ids.shape
    if cancel_mask.shape != (batch, slots) or cancel_mask.dtype != torch.bool:
        raise ValueError("cancel_mask must be bool with [batch, slots] shape")
    device = ids.device
    if cancel_mask.device != device or balances.device != device or used_capacity.device != device:
        raise ValueError("all cancellation tensors must already share one device")
    if balances.dtype != torch.int64 or used_capacity.dtype != torch.int64 or balances.shape[0] != batch:
        raise ValueError("balances and used_capacity must be int64 with the same batch size")
    if disqualified is None:
        disqualified = torch.zeros_like(balances, dtype=torch.bool)
    if disqualified.shape != balances.shape or disqualified.dtype != torch.bool or disqualified.device != device:
        raise ValueError("disqualified must be bool [batch, teams] on the state device")

    safe_team = contracts.team_ids.clamp(min=0, max=max(0, balances.shape[1] - 1))
    team_dq = disqualified.gather(1, safe_team)
    cancellable = (cancel_mask & (ids >= 0) & ((status == QUEUED) | (status == ACTIVE)) & ~team_dq)
    active = cancellable & (status == ACTIVE)
    queued = cancellable & (status == QUEUED)
    queued_ticks = torch.where(tick < contracts.end_ticks, contracts.durations,
                               torch.zeros_like(contracts.durations))
    active_ticks = (contracts.durations - (tick - contracts.start_ticks)).clamp_min(0)
    remaining = torch.where(queued, queued_ticks, torch.where(active, active_ticks, 0))
    original_cost = contracts.offered_prices * contracts.quantities * contracts.durations
    remaining_cost = contracts.offered_prices * contracts.quantities * remaining
    refunds = remaining_cost - torch.div(remaining_cost * penalty_percent, 100, rounding_mode="floor")
    refunds = torch.minimum(refunds, original_cost) * cancellable

    next_balances = balances.scatter_add(1, safe_team, refunds)
    next_used = used_capacity.clone()
    n_suppliers = used_capacity.shape[1]
    for supplier_id in range(n_suppliers):
        released = (contracts.quantities * active * (contracts.supplier_ids == supplier_id)).sum(dim=1)
        next_used[:, supplier_id] -= released
    next_status = torch.where(cancellable, CANCELLED, status).to(torch.int8)
    updated = ContractBatch(
        ids=contracts.ids, team_ids=contracts.team_ids, store_ids=contracts.store_ids,
        supplier_ids=contracts.supplier_ids, quantities=contracts.quantities,
        offered_prices=contracts.offered_prices, submitted_ticks=contracts.submitted_ticks,
        durations=contracts.durations, start_ticks=contracts.start_ticks,
        end_ticks=contracts.end_ticks, statuses=next_status,
    )
    return {"contracts": updated, "balances": next_balances,
            "used_capacity": next_used, "refunds": refunds}


def sign_contracts(
    contracts: ContractBatch,
    request_mask: torch.Tensor,
    team_ids: torch.Tensor,
    store_ids: torch.Tensor,
    supplier_ids: torch.Tensor,
    quantities: torch.Tensor,
    offered_prices: torch.Tensor,
    durations: torch.Tensor,
    owners: torch.Tensor,
    supplier_prices: torch.Tensor,
    supplier_capacity: torch.Tensor,
    balances: torch.Tensor,
    next_ids: torch.Tensor,
    tick: int,
    max_duration_ticks: int,
    max_contracts_per_team: int,
    max_live_contracts_per_team: int,
    disqualified: torch.Tensor | None = None,
    playing: torch.Tensor | None = None,
) -> dict[str, torch.Tensor | ContractBatch]:
    """Apply ordered batched contract-sign requests with fixed-slot storage.

    Action columns are processed in order (for example team then store slot),
    matching Engine's sequential action handling when requests compete for a
    team's limits or remaining cash. Rejected actions do not consume a slot or
    contract ID. Contract IDs and balance updates remain per-game tensors.
    """
    if type(tick) is not int or tick < 0 or max_duration_ticks < 1:
        raise ValueError("invalid tick or maximum duration")
    if min(max_contracts_per_team, max_live_contracts_per_team) < 1:
        raise ValueError("contract limits must be positive")
    ids = contracts.ids
    batch, slots = ids.shape
    device = ids.device
    action_tensors = (request_mask, team_ids, store_ids, supplier_ids, quantities, offered_prices, durations)
    if any(t.device != device for t in action_tensors):
        raise ValueError("actions and contracts must already share one device")
    if request_mask.ndim != 2 or request_mask.dtype != torch.bool:
        raise ValueError("request_mask must be bool [batch, actions]")
    action_shape = request_mask.shape
    if any(t.shape != action_shape or t.dtype != torch.int64 for t in action_tensors[1:]):
        raise ValueError("contract action fields must be int64 with request_mask shape")
    if action_shape[0] != batch or balances.ndim != 2 or balances.shape[0] != batch:
        raise ValueError("action, team, and contract batch dimensions must match")
    n_teams, n_stores = balances.shape[1], owners.shape[1]
    n_suppliers = supplier_prices.numel()
    if owners.shape != (batch, n_stores) or supplier_prices.shape != supplier_capacity.shape:
        raise ValueError("owner/supplier map tensors have inconsistent shapes")
    map_tensors = (owners, supplier_prices, supplier_capacity)
    if any(t.device != device or t.dtype != torch.int64 for t in map_tensors):
        raise ValueError("owners and supplier constants must be int64 on the contract device")
    if balances.dtype != torch.int64 or balances.device != device or next_ids.shape != (batch,) \
            or next_ids.dtype != torch.int64 or next_ids.device != device:
        raise ValueError("balances and next_ids must be int64 on the contract device")
    if disqualified is None:
        disqualified = torch.zeros_like(balances, dtype=torch.bool)
    if playing is None:
        playing = torch.ones(batch, dtype=torch.bool, device=device)
    if (disqualified.shape != balances.shape or disqualified.dtype != torch.bool
            or disqualified.device != device or playing.shape != (batch,)
            or playing.dtype != torch.bool or playing.device != device):
        raise ValueError("disqualified/playing masks have invalid shapes or devices")

    updated = contracts
    next_balances = balances.clone()
    ids_out = torch.full(action_shape, -1, dtype=torch.int64, device=device)
    batch_rows = torch.arange(batch, device=device)

    for action in range(action_shape[1]):
        team = team_ids[:, action]
        store = store_ids[:, action]
        supplier = supplier_ids[:, action]
        qty = quantities[:, action]
        price = offered_prices[:, action]
        duration = durations[:, action]
        team_valid = (team >= 0) & (team < n_teams)
        store_valid = (store >= 0) & (store < n_stores)
        supplier_valid = (supplier >= 0) & (supplier < n_suppliers)
        safe_team = team.clamp(0, n_teams - 1)
        safe_store = store.clamp(0, n_stores - 1)
        safe_supplier = supplier.clamp(0, n_suppliers - 1)
        owns_store = owners.gather(1, safe_store.unsqueeze(1)).squeeze(1) == team
        supplier_price = supplier_prices[safe_supplier]
        supplier_cap = supplier_capacity[safe_supplier]
        cost = price * qty * duration

        same_team = (updated.team_ids == team.unsqueeze(1)) & (updated.ids >= 0)
        total_contracts = same_team.sum(dim=1)
        live_contracts = same_team & ((updated.statuses == QUEUED) | (updated.statuses == ACTIVE))
        live_count = live_contracts.sum(dim=1)
        free_slots = updated.ids < 0
        has_free_slot = free_slots.any(dim=1)
        slot = free_slots.to(torch.int64).argmax(dim=1)
        can_sign = (
            request_mask[:, action] & playing & team_valid & store_valid & supplier_valid & owns_store
            & ~disqualified.gather(1, safe_team.unsqueeze(1)).squeeze(1)
            & (price >= supplier_price) & (price <= 1_000_000) & (qty > 0) & (qty <= supplier_cap)
            & (duration > 0) & (duration <= max_duration_ticks)
            & (cost <= next_balances.gather(1, safe_team.unsqueeze(1)).squeeze(1))
            & (total_contracts < max_contracts_per_team)
            & (live_count < max_live_contracts_per_team) & has_free_slot
        )

        def put(old: torch.Tensor, values: torch.Tensor) -> torch.Tensor:
            current = old.gather(1, slot.unsqueeze(1)).squeeze(1)
            replacement = torch.where(can_sign, values, current)
            return old.scatter(1, slot.unsqueeze(1), replacement.unsqueeze(1))

        assigned_id = torch.where(can_sign, next_ids, torch.full_like(next_ids, -1))
        ids_out[:, action] = assigned_id
        updated = ContractBatch(
            ids=put(updated.ids, assigned_id),
            team_ids=put(updated.team_ids, team),
            store_ids=put(updated.store_ids, store),
            supplier_ids=put(updated.supplier_ids, supplier),
            quantities=put(updated.quantities, qty),
            offered_prices=put(updated.offered_prices, price),
            submitted_ticks=put(updated.submitted_ticks, torch.full_like(team, tick)),
            durations=put(updated.durations, duration),
            start_ticks=put(updated.start_ticks, torch.zeros_like(team)),
            end_ticks=put(updated.end_ticks, torch.full_like(team, tick) + duration),
            statuses=put(updated.statuses.to(torch.int64), torch.full_like(team, QUEUED)).to(torch.int8),
        )
        next_balances = next_balances.scatter_add(
            1, safe_team.unsqueeze(1), (-cost * can_sign).unsqueeze(1),
        )
        next_ids = next_ids + can_sign.to(torch.int64)

    return {"contracts": updated, "balances": next_balances, "next_ids": next_ids,
            "accepted_ids": ids_out}
