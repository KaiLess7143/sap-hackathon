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
