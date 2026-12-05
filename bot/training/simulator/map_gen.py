"""Random legal maps, so tuned bots learn the game and not the default map (D11).

The map is built as a server snapshot and loaded with `load_runtime_map`, the
same path a live game uses. Game rules are never randomized.
"""
from __future__ import annotations

import random

from .map_loader import GameMap, load_runtime_map

# Units a zone buys per inhabitant and tick near the demand-optimal price
# (1.5 per customer x about 0.37 willing); sizes total supplier capacity.
SALES_PER_PERSON = 0.55


def random_snapshot(rng: random.Random, teams: int) -> dict:
    zone_count = rng.randint(5, 12)
    # at least one store per zone, at least 8, at most the interface cap of 32
    store_count = min(32, max(8, zone_count, round(teams * rng.uniform(0.6, 1.6))))
    populations = [rng.randint(150, 600) for _ in range(zone_count)]
    membership: list[set[int]] = [set() for _ in range(zone_count)]
    for store in range(store_count):
        covered = rng.choices((1, 2, 3), weights=(6, 3, 1))[0]
        for zone in rng.sample(range(zone_count), covered):
            membership[zone].add(store)
    for zone in range(zone_count):
        if not membership[zone]:
            membership[zone].add(rng.randrange(store_count))

    supplier_count = rng.randint(4, 10)
    total = sum(populations) * SALES_PER_PERSON * rng.uniform(0.8, 2.8)
    shares = [rng.uniform(0.6, 1.4) for _ in range(supplier_count)]
    base = rng.randint(14, 24)
    suppliers = [{"id": i, "name": f"Supplier {i}", "pricePerUnit": base + rng.randint(0, 6),
                  "capacityPerTick": max(20, round(total * share / sum(shares)))}
                 for i, share in enumerate(shares)]
    return {
        "state": {
            "zones": [{"id": z, "name": f"Zone {z}", "population": populations[z],
                       "storeIds": sorted(membership[z])} for z in range(zone_count)],
            "stores": [{"id": s, "name": f"Store {s}"} for s in range(store_count)],
        },
        "stores": [{"id": s, "shelfCapacity": rng.randrange(150, 501, 10)} for s in range(store_count)],
        "suppliers": suppliers,
    }


def random_map(rng: random.Random, teams: int) -> GameMap:
    return load_runtime_map(random_snapshot(rng, teams))
