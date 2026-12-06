"""Tensor-native PLAYING decisions for the fixed StrongBot strategy.

This module intentionally accepts and mutates ``CudaTensorEngine`` only. It
does not mirror the engine to Python or call ``Engine.sign_contract``. The
caller supplies a per-game action permutation generated from the same CPU RNG
stream as the paired reference; fixed-shape action rows are sorted on-device
before contract IDs are allocated.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import torch


def _profile_value(profile: Any, name: str, default: int) -> int:
    if isinstance(profile, Mapping):
        return int(profile.get(name, default))
    return int(getattr(profile, name, default))


def _normalize_profiles(profiles, team_ids: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Return price/quantity arrays in CudaTensorEngine team-index order."""
    if isinstance(profiles, Mapping):
        by_team = {int(team_id): profile for team_id, profile in profiles.items()}
    else:
        rows = list(profiles)
        if len(rows) != len(team_ids):
            raise ValueError(f"expected {len(team_ids)} StrongBot profiles, got {len(rows)}")
        if rows and (isinstance(rows[0], Mapping) and "team_id" in rows[0] or hasattr(rows[0], "team_id")):
            by_team = {
                int(profile["team_id"] if isinstance(profile, Mapping) else profile.team_id): profile
                for profile in rows
            }
        else:
            by_team = dict(zip(team_ids, rows, strict=True))
    missing = set(team_ids) - set(by_team)
    if missing:
        raise ValueError(f"missing StrongBot profiles for team IDs {sorted(missing)}")
    prices = tuple(_profile_value(by_team[tid], "price", 45) for tid in team_ids)
    quantities = tuple(_profile_value(by_team[tid], "quantity", 225) for tid in team_ids)
    if any(price < 1 for price in prices):
        raise ValueError("StrongBot prices must be positive integers")
    if any(quantity <= 0 for quantity in quantities):
        raise ValueError("StrongBot quantities must be positive integers")
    return prices, quantities


def apply_strongbot_actions(state, profiles, action_order: torch.Tensor) -> None:
    """Apply one tick of StrongBot decisions to a CUDA-resident engine batch.

    Args:
        state: ``CudaTensorEngine`` in PLAYING, with fixed-width contract slots.
        profiles: Mapping of team ID to profile, or one profile per
            ``state.team_ids`` entry. A profile can be a ``StrongBot`` or a
            mapping with ``price`` and ``quantity`` fields.
        action_order: ``[batch, teams]`` tensor containing team IDs, not team
            indices. Each row is a permutation drawn from the corresponding
            reference Engine RNG before this call. A CPU tensor is copied once
            as a batch; CUDA tensors incur no host/device round trip.

    The method mutates prices, balances, contract arrays and next IDs in place.
    Store prices are set for every owned store. Contract submissions follow
    StrongBot's store order, budget, live-pipeline, duration and game-end rules.
    Contract rows are kept fixed-shape and ordered per game; invalid decisions
    are masked instead of compacted with CUDA ``nonzero`` (which synchronizes).
    """
    if not isinstance(action_order, torch.Tensor):
        action_order = torch.as_tensor(action_order)
    if action_order.ndim != 2:
        raise ValueError("action_order must have shape [batch, teams]")
    batch, team_count = action_order.shape
    if batch != state.batch_size or team_count != state.num_teams:
        raise ValueError("action_order shape must match the tensor state batch and team count")
    order = action_order.to(device=state.device, dtype=torch.int64)

    team_ids = tuple(state.team_ids)
    profile_prices, profile_quantities = _normalize_profiles(profiles, team_ids)
    device = state.device
    # Keep immutable profile/topology tensors beside the resident state. The
    # action call then transfers no per-team data after the first invocation.
    store_count = len(state.game_map.stores)
    suppliers_sorted = tuple(sorted(state.game_map.suppliers,
                                    key=lambda supplier: (supplier.price_per_unit, supplier.id)))
    static_key = (team_ids, profile_prices, profile_quantities, store_count,
                  tuple(s.id for s in suppliers_sorted), str(device))
    static = getattr(state, "_strongbot_action_static", None)
    if static is None or static["key"] != static_key:
        static = {
            "key": static_key,
            "team_ids": torch.tensor(team_ids, dtype=torch.int64, device=device),
            "prices": torch.tensor(profile_prices, dtype=torch.int64, device=device),
            "quantities": torch.tensor(profile_quantities, dtype=torch.int64, device=device),
            "store_ids": torch.arange(store_count, dtype=torch.int64, device=device),
            "suppliers": torch.tensor([s.id for s in suppliers_sorted], dtype=torch.int64, device=device),
        }
        state._strongbot_action_static = static
    team_id_tensor = static["team_ids"]
    price_by_team = static["prices"]
    qty_by_team = static["quantities"]
    store_ids = static["store_ids"]
    max_owned_stores = state.rules.auction_max_stores_per_team
    if max_owned_stores > 2:
        raise ValueError("StrongBot tensor action supports at most two store slots")

    # Invert the supplied per-game team-ID order to get each team slot's rank.
    # Input validity (every row is a permutation) is checked by the paired
    # differential runner, avoiding a device->host scalar sync here.
    matches = order[:, :, None] == team_id_tensor[None, None, :]
    action_rank = matches.to(torch.int64).argmax(dim=1)  # [B,T], 0-based order

    owns = state.store_owner[:, None, :] == team_id_tensor[None, :, None]
    # Avoid .item() on CUDA; the backend contract is max two stores/team.
    # Production game setup enforces this through GameRules.
    ordered_store_ids = torch.where(owns, store_ids[None, None, :], store_count)
    ordered_store_ids = ordered_store_ids.sort(dim=2, stable=True).values[:, :, :2]
    store_valid = ordered_store_ids < store_count

    # StrongBot calls set_price for every owned store on each tick.
    team_prices = price_by_team[None, :, None].expand(batch, -1, store_count)
    new_prices = torch.where(owns, team_prices, 0).sum(dim=1)
    state.store_price = torch.where(state.store_owner >= 0, new_prices, state.store_price)

    max_duration = max(1, min(state.playing_ticks,
                              math.floor(state.playing_ticks * state.rules.max_contract_duration_fraction)))
    if max_duration < 2:
        return

    supplier_for_slot = static["suppliers"][:2]
    supplier_prices = state._supplier_price[supplier_for_slot]
    supplier_caps = state._supplier_capacity[supplier_for_slot]
    shelf_caps = state._shelf_capacity[ordered_store_ids.clamp(0, store_count - 1)]
    qty = torch.minimum(
        qty_by_team[None, :, None].expand(batch, -1, 2),
        torch.minimum(shelf_caps, supplier_caps[None, None, :]),
    )
    offered = supplier_prices[None, None, :].expand(batch, team_count, -1)
    duration = torch.full((batch, team_count, 2), max_duration, dtype=torch.int64, device=device)

    # Counts and same-store live pipeline constraints match Engine.sign_contract
    # and StrongBot.act_playing. Contracts are per-team padded records [B,T,C].
    contract_valid = state.contract_id > 0
    queued = state.contract_status == 1
    active = state.contract_status == 2
    live = queued | active
    history_count = contract_valid.sum(dim=2)
    live_count = live.sum(dim=2)
    balance_left = state.balance.clone()
    sign_slots = []

    for slot in range(2):
        candidate_store = ordered_store_ids[:, :, slot]
        valid_store = store_valid[:, :, slot]
        same_store = state.contract_store == candidate_store[:, :, None]
        long_pipeline = live & (queued | (state.contract_end > state.tick[:, None, None] + 1))
        blocked_store = (same_store & long_pipeline).any(dim=2)
        cost = offered[:, :, slot] * qty[:, :, slot] * duration[:, :, slot]
        valid = (
            valid_store & (state.tick[:, None] < state.playing_ticks - 2) &
            (qty[:, :, slot] > 0) & (~blocked_store) &
            (history_count < state.rules.max_contracts_per_team) &
            (live_count < state.rules.max_live_contracts_per_team) &
            (cost <= balance_left)
        )
        sign_slots.append(valid)
        balance_left = balance_left - torch.where(valid, cost, 0)
        history_count = history_count + valid.to(torch.int64)
        live_count = live_count + valid.to(torch.int64)

    sign = torch.stack(sign_slots, dim=2)  # [B,T,2]

    # Flatten candidate rows, then sort by the exact CPU order: shuffled team
    # rank first and sorted store slot second. Stable order breaks all ties.
    b_idx = torch.arange(batch, device=device)[:, None, None].expand(batch, team_count, 2)
    t_idx = torch.arange(team_count, device=device)[None, :, None].expand(batch, team_count, 2)
    slot_idx = torch.arange(2, device=device)[None, None, :].expand(batch, team_count, 2)
    seq_key = action_rank[:, :, None] * 2 + slot_idx
    permutation = torch.argsort(seq_key.reshape(batch, -1), dim=1, stable=True)

    def ordered(value):
        flat = value.reshape(batch, -1)
        return torch.gather(flat, 1, permutation).reshape(-1)

    batch_rows = torch.gather(b_idx.reshape(batch, -1), 1, permutation).reshape(-1)
    team_rows = torch.gather(t_idx.reshape(batch, -1), 1, permutation).reshape(-1)
    store_rows = ordered(ordered_store_ids)
    supplier_rows = ordered(supplier_for_slot[None, None, :].expand(batch, team_count, -1))
    qty_rows = ordered(qty)
    price_rows = ordered(offered)
    duration_rows = ordered(duration)
    accepted_rows = ordered(sign)

    # The companion CudaTensorEngine append API assigns IDs with a batched
    # masked prefix sum and writes first-free per-team contract slots.
    state.append_contracts(
        batch_rows, team_rows, store_rows, supplier_rows, qty_rows,
        price_rows, duration_rows, accepted_rows,
    )
