"""Deterministic, bounded perturbations of a SpiceRush :class:`GameMap`.

Variants retain all names, IDs, suppliers' prices, and zone/store adjacency.
Only zone populations and store/supplier capacities change, by at most the
configured fraction of each original value. Aggregate totals are intentionally
not conserved; independent local changes create mild demand/capacity diversity.
The caller should continue sampling the exact base map for held-out evaluation.
"""
from __future__ import annotations

import math
import random

from .map_loader import GameMap

DEFAULT_MAX_FRACTION = 0.05


def generate_map_variant(
    base_map: GameMap,
    seed: int,
    *,
    max_fraction: float = DEFAULT_MAX_FRACTION,
) -> GameMap:
    """Return a reproducible shallow economic variation of ``base_map``.

    For each population, shelf capacity, and supplier capacity, draw an
    independent integer delta uniformly from ``[-floor(v*f), floor(v*f)]``.
    This guarantees each changed value stays within the requested relative
    bound. Adjacency, prices, IDs, names, and the input object remain unchanged.

    ``max_fraction`` is capped at 5% to keep this helper from producing maps
    outside the training plan's mild-variation envelope.
    """
    if not isinstance(base_map, GameMap):
        raise TypeError("base_map must be a GameMap")
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    if not math.isfinite(max_fraction) or not 0.0 <= max_fraction <= DEFAULT_MAX_FRACTION:
        raise ValueError(f"max_fraction must be between 0 and {DEFAULT_MAX_FRACTION}")

    rng = random.Random(seed)

    def perturbed(value: int) -> int:
        radius = math.floor(value * max_fraction)
        return value + rng.randint(-radius, radius) if radius else value

    # Import locally to avoid any change to the canonical map loader API.
    from .map_loader import GameMap as GameMapType, Store, Supplier, Zone

    zones = [
        Zone(z.id, z.name, perturbed(z.population), list(z.store_ids), z.source_id)
        for z in base_map.zones
    ]
    stores = [
        Store(s.id, s.name, perturbed(s.shelf_capacity), list(s.zone_ids), s.source_id)
        for s in base_map.stores
    ]
    suppliers = [
        Supplier(s.id, s.name, s.price_per_unit, perturbed(s.capacity_per_tick), s.source_id)
        for s in base_map.suppliers
    ]
    return GameMapType(zones=zones, stores=stores, suppliers=suppliers)
