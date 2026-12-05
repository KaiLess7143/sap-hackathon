"""Batched PyTorch market transition for the GPU simulator.

This module intentionally implements one well-defined slice of the full game:
deliveries enter shelves, stores sell against zone demand, revenue is credited,
and ratings change. Auction and contract lifecycle state remain owned by the
reference ``Engine`` until their tensor equivalents pass differential tests.
All game-varying inputs have a leading batch dimension and remain on ``device``.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch

from .map_loader import GameMap
from .rules import GameRules


@dataclass(frozen=True)
class TorchMap:
    """Immutable map constants copied once to the target device."""

    store_zone: torch.Tensor       # [stores, zones], bool
    zone_population: torch.Tensor  # [zones], int64
    shelf_capacity: torch.Tensor  # [stores], int64
    average_wholesale_cost: float

    @classmethod
    def from_game_map(cls, game_map: GameMap, device: str | torch.device = "cpu") -> "TorchMap":
        zones, stores = len(game_map.zones), len(game_map.stores)
        incidence = torch.zeros((stores, zones), dtype=torch.bool, device=device)
        for store in game_map.stores:
            if store.zone_ids:
                incidence[store.id, torch.tensor(store.zone_ids, dtype=torch.long, device=device)] = True
        return cls(
            store_zone=incidence,
            zone_population=torch.tensor([z.population for z in game_map.zones], dtype=torch.int64, device=device),
            shelf_capacity=torch.tensor([s.shelf_capacity for s in game_map.stores], dtype=torch.int64,
                                        device=device),
            average_wholesale_cost=game_map.avg_wholesale_cost,
        )


def _java_round(x: torch.Tensor) -> torch.Tensor:
    """Java Math.round for the nonnegative values used by market demand."""
    return torch.floor(x + 0.5).to(torch.int64)


def market_step(
    game_map: TorchMap,
    rules: GameRules,
    owners: torch.Tensor,
    ratings: torch.Tensor,
    prices: torch.Tensor,
    stocks: torch.Tensor,
    balances: torch.Tensor,
    revenues: torch.Tensor,
    deliveries: torch.Tensor | None = None,
) -> dict[str, torch.Tensor]:
    """Apply one batched tick of deliveries, sales, revenue, and rating updates.

    Shapes are ``owners/ratings/prices/stocks/deliveries=[B,S]`` and
    ``balances/revenues=[B,T]``. ``owners`` is -1 for an unowned store.
    Monetary and count tensors must be int64; ratings are computed in float64
    to match the Python reference closely. Inputs are not mutated.

    ``deliveries`` contains already-selected active-contract quantities per
    store. Contract activation, capacity arbitration, and end-tick expiration
    are deliberately separate until their tensor port is implemented.
    """
    if owners.ndim != 2 or ratings.shape != owners.shape or prices.shape != owners.shape or stocks.shape != owners.shape:
        raise ValueError("owners, ratings, prices, and stocks must share [batch, stores] shape")
    batch, n_stores = owners.shape
    if n_stores != game_map.store_zone.shape[0] or balances.ndim != 2 or revenues.shape != balances.shape:
        raise ValueError("state shape does not match map/team tensors")
    if balances.shape[0] != batch or balances.dtype != torch.int64 or revenues.dtype != torch.int64:
        raise ValueError("balances and revenues must be int64 with the same batch size")
    if owners.dtype != torch.int64 or prices.dtype != torch.int64 or stocks.dtype != torch.int64:
        raise ValueError("owners, prices, and stocks must be int64")
    device = owners.device
    tensors = (ratings, prices, stocks, balances, revenues)
    if any(t.device != device for t in tensors) or game_map.store_zone.device != device:
        raise ValueError("state tensors and TorchMap must already be on the same device")
    if deliveries is None:
        deliveries = torch.zeros_like(stocks)
    if deliveries.shape != stocks.shape or deliveries.dtype != torch.int64:
        raise ValueError("deliveries must be int64 with [batch, stores] shape")
    if deliveries.device != device:
        raise ValueError("deliveries must already be on the state device")

    incidence = game_map.store_zone
    zone_pop = game_map.zone_population
    shelf = game_map.shelf_capacity
    ratings64 = ratings.to(dtype=torch.float64)
    owned = owners >= 0
    incidence_b = incidence.unsqueeze(0)
    eligible = incidence_b & owned.unsqueeze(-1)

    # Delivery occurs before shopping; excess stock is capped at shelf capacity.
    stock = torch.minimum(stocks + deliveries, shelf.unsqueeze(0))

    rating_by_zone = torch.einsum("bs,sz->bz", ratings64 * owned, incidence.to(torch.float64))
    # Use actual store ratings in the share numerator (the weighted sum above
    # is only the denominator).
    customer_share = torch.where(
        rating_by_zone.unsqueeze(1) > 0,
        zone_pop.to(torch.float64).view(1, 1, -1) * ratings64.unsqueeze(-1)
        / rating_by_zone.unsqueeze(1).clamp_min(torch.finfo(torch.float64).tiny),
        torch.zeros((batch, n_stores, incidence.shape[1]), dtype=torch.float64, device=device),
    )
    customers = _java_round(customer_share) * eligible
    max_demand = _java_round(customers.to(torch.float64) * rules.demand_per_customer)

    price64 = prices.to(torch.float64).unsqueeze(-1)
    frac = torch.where(price64 > 0,
                       (1.0 - price64 / (rules.demand_elasticity_k * game_map.average_wholesale_cost)).clamp_min(0.0),
                       torch.ones_like(price64))
    willing = _java_round(max_demand.to(torch.float64) * frac)
    willing = willing * incidence_b
    total_willing = willing.sum(dim=-1)
    available = torch.minimum(stock, total_willing)
    denominator = total_willing.clamp_min(1).unsqueeze(-1)
    numerators = available.unsqueeze(-1) * willing
    allocation = torch.div(numerators, denominator, rounding_mode="floor")
    remainder_num = numerators.remainder(denominator)
    remainder_count = (available - allocation.sum(dim=-1)).clamp_min(0)

    # Stable descending sort preserves lower zone index as the exact tie break.
    order = torch.argsort(remainder_num, dim=-1, descending=True, stable=True)
    ranks = torch.argsort(order, dim=-1, stable=True)
    extra = (ranks < remainder_count.unsqueeze(-1)) & incidence_b
    allocation = allocation + extra.to(torch.int64)
    sold = torch.minimum(willing, allocation)
    sold = sold * incidence_b
    total_sold = sold.sum(dim=-1)
    next_stock = stock - total_sold

    store_revenue = (sold.sum(dim=-1) * prices) * owned
    safe_owner = owners.clamp_min(0)
    next_balances = balances.scatter_add(1, safe_owner, store_revenue)
    next_revenues = revenues.scatter_add(1, safe_owner, store_revenue)

    zone_sold = sold.sum(dim=1)
    zone_units = zone_sold
    zone_value = (sold.to(torch.float64) * prices.to(torch.float64).unsqueeze(-1)).sum(dim=1)
    sellers = (sold > 0).sum(dim=1)
    zone_average = torch.where((zone_units > 0) & (sellers >= 2),
                               zone_value / zone_units.clamp_min(1),
                               torch.zeros_like(zone_value))

    fulfillment_gap = total_sold.to(torch.float64) / total_willing.clamp_min(1) - rules.fulfillment_target
    fulfillment_scale = torch.where(fulfillment_gap >= 0, rules.fulfillment_reward_scale,
                                    rules.stockout_penalty_scale)
    fulfillment = torch.where(total_willing > 0, fulfillment_gap * fulfillment_scale, 0.0)
    sold_total64 = total_sold.to(torch.float64).unsqueeze(-1)
    relative_price_delta = torch.where(
        (zone_average.unsqueeze(1) > 0) & (sold > 0),
        (zone_average.unsqueeze(1) - prices.to(torch.float64).unsqueeze(-1))
        / zone_average.unsqueeze(1).clamp_min(torch.finfo(torch.float64).tiny),
        torch.zeros_like(sold, dtype=torch.float64),
    )
    price_adjustment = (sold.to(torch.float64) / sold_total64.clamp_min(1.0)
                        * relative_price_delta).sum(dim=-1) * rules.rating_delta_scale
    next_ratings = torch.where(owned,
                               (ratings64 + fulfillment + price_adjustment).clamp(rules.min_rating,
                                                                                 rules.max_rating),
                               ratings64)

    return {"stocks": next_stock, "balances": next_balances, "revenues": next_revenues,
            "ratings": next_ratings, "sold": sold, "willing": willing,
            "zone_average": zone_average}
