"""Loads the SpiceRush map (zones, stores, suppliers) from the same YAML
files the real game server reads, so the simulator never hardcodes map
numbers. See docs/GAME_MANUAL.md: "Do not hardcode the map."
"""
from __future__ import annotations

import os
import json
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
    source_id: int | None = None


@dataclass
class Store:
    id: int
    name: str
    shelf_capacity: int
    zone_ids: list[int] = field(default_factory=list)
    source_id: int | None = None


@dataclass
class Zone:
    id: int
    name: str
    population: int
    store_ids: list[int] = field(default_factory=list)
    source_id: int | None = None


@dataclass
class GameMap:
    zones: list[Zone]
    stores: list[Store]
    suppliers: list[Supplier]

    def __post_init__(self):
        if not self.zones or not self.stores or not self.suppliers:
            raise ValueError("map must contain zones, stores and suppliers")
        for collection in (self.zones, self.stores, self.suppliers):
            if [x.id for x in collection] != list(range(len(collection))):
                raise ValueError("internal map IDs must be dense; normalize external IDs first")
        if any(s.price_per_unit <= 0 or s.capacity_per_tick <= 0 for s in self.suppliers):
            raise ValueError("supplier price and capacity must be positive")
        if any(s.shelf_capacity <= 0 for s in self.stores) or any(z.population < 0 for z in self.zones):
            raise ValueError("invalid shelf capacity or population")
        for zone in self.zones:
            if len(zone.store_ids) != len(set(zone.store_ids)):
                raise ValueError("duplicate zone/store association")
            for sid in zone.store_ids:
                if not 0 <= sid < len(self.stores) or zone.id not in self.stores[sid].zone_ids:
                    raise ValueError("inconsistent zone/store association")
        for store in self.stores:
            for zid in store.zone_ids:
                if not 0 <= zid < len(self.zones) or store.id not in self.zones[zid].store_ids:
                    raise ValueError("inconsistent store/zone association")

    @property
    def avg_wholesale_cost(self) -> float:
        """Average listed supplier price, used for the reservation price
        (docs/GAME_MANUAL.md "How Customers Shop")."""
        return sum(s.price_per_unit for s in self.suppliers) / len(self.suppliers)


def load_map(config_dir: str | Path | None = None) -> GameMap:
    config_dir = Path(config_dir or os.environ.get("SPICERUSH_CONFIG_DIR") or _DEFAULT_CONFIG_DIR)
    if config_dir.is_file():
        with config_dir.open() as f:
            return load_runtime_map(json.load(f))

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


def load_runtime_map(snapshot: dict) -> GameMap:
    """Normalize a bundle of GET /game/state, /stores/{id}, /suppliers.

    Expected keys: state, stores (list of full store details), suppliers (list).
    External IDs are retained for replay; sorted IDs preserve upstream zone ties.
    Missing shelf capacities are errors, never guessed from the default map.
    """
    state = snapshot["state"]
    details = {s["id"]: s for s in snapshot["stores"]}
    raw_stores = sorted(state["stores"], key=lambda s: s["id"])
    ids = {s["id"]: i for i, s in enumerate(raw_stores)}
    if len(ids) != len(raw_stores):
        raise ValueError("duplicate store ID")
    stores = [Store(i, s["name"], int(details[s["id"]]["shelfCapacity"]), source_id=s["id"])
              for i, s in enumerate(raw_stores)]
    zones = []
    for i, z in enumerate(sorted(state["zones"], key=lambda z: z["id"])):
        store_ids = [ids[sid] for sid in z["storeIds"]]
        zones.append(Zone(i, z["name"], int(z["population"]), store_ids, z["id"]))
        for sid in store_ids:
            stores[sid].zone_ids.append(i)
    suppliers = []
    for i, s in enumerate(sorted(snapshot["suppliers"], key=lambda s: s["id"])):
        if s.get("productCategory", "PRODUCE") != "PRODUCE" or s.get("qualityTier", "STANDARD") != "STANDARD":
            raise ValueError("the competition simulator supports PRODUCE/STANDARD only")
        suppliers.append(Supplier(i, s["name"], int(s["pricePerUnit"]), int(s["capacityPerTick"]), s["id"]))
    return GameMap(zones, stores, suppliers)
