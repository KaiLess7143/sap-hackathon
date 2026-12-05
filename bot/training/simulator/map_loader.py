"""Loads the SpiceRush map (zones, stores, suppliers) from the same YAML
files the real game server reads, so the simulator never hardcodes map
numbers. See docs/GAME_MANUAL.md: "Do not hardcode the map."
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

# Default: ../../../../SpiceRush/game-server/.../config relative to this
# file (sap-hackathon/bot/training/simulator/map_loader.py -> the shared
# parent of both repo checkouts -> SpiceRush/...). Override with the
# SPICERUSH_CONFIG_DIR env var on a machine with a different layout (e.g.
# the training server, where only this repo may be checked out).
_DEFAULT_CONFIG_DIR = (
    Path(__file__).resolve().parents[4]
    / "SpiceRush" / "game-server" / "src" / "main" / "resources" / "config"
)


@dataclass
class Supplier:
    id: int
    name: str
    price_per_unit: int
    capacity_per_tick: int


@dataclass
class Store:
    id: int
    name: str
    shelf_capacity: int
    zone_ids: list[int] = field(default_factory=list)


@dataclass
class Zone:
    id: int
    name: str
    population: int
    store_ids: list[int] = field(default_factory=list)


@dataclass
class GameMap:
    zones: list[Zone]
    stores: list[Store]
    suppliers: list[Supplier]

    @property
    def avg_wholesale_cost(self) -> float:
        """Average listed supplier price, used for the reservation price
        (docs/GAME_MANUAL.md "How Customers Shop")."""
        return sum(s.price_per_unit for s in self.suppliers) / len(self.suppliers)


def load_map(config_dir: str | Path | None = None) -> GameMap:
    config_dir = Path(config_dir or os.environ.get("SPICERUSH_CONFIG_DIR") or _DEFAULT_CONFIG_DIR)

    with open(config_dir / "zones.yaml") as f:
        zones_raw = yaml.safe_load(f)["zones"]
    with open(config_dir / "stores.yaml") as f:
        stores_raw = yaml.safe_load(f)["stores"]
    with open(config_dir / "suppliers.yaml") as f:
        suppliers_raw = yaml.safe_load(f)["suppliers"]

    store_name_to_id = {s["name"]: i for i, s in enumerate(stores_raw)}
    stores = [
        Store(id=i, name=s["name"], shelf_capacity=int(s["shelfCapacity"]))
        for i, s in enumerate(stores_raw)
    ]

    zones: list[Zone] = []
    for zi, z in enumerate(zones_raw):
        store_ids = [store_name_to_id[name] for name in z["stores"]]
        zones.append(Zone(id=zi, name=z["name"], population=int(z["population"]), store_ids=store_ids))
        for sid in store_ids:
            stores[sid].zone_ids.append(zi)

    suppliers = [
        Supplier(
            id=i,
            name=s["name"],
            price_per_unit=int(s["pricePerUnit"]),
            capacity_per_tick=int(s["capacityPerTick"]),
        )
        for i, s in enumerate(suppliers_raw)
    ]

    return GameMap(zones=zones, stores=stores, suppliers=suppliers)
