"""Pre-game features (same for sim Engine and LiveEngine) and their fixed normalisation."""
from __future__ import annotations

import math

ORDER = ("logT", "teams", "scarcity", "share2", "pop", "popcv", "cash")


def game_features(engine) -> dict:
    zones, stores = engine.map.zones, engine.map.stores
    teams = max(1, len(engine.teams))
    pops = [z.population for z in zones] or [0]
    mean = sum(pops) / len(pops)
    var = sum((p - mean) ** 2 for p in pops) / len(pops)
    two = sum(len(s.zone_ids) >= 2 for s in stores) / max(1, len(stores))
    return {"T": int(engine.playing_ticks), "teams": teams, "stores_per_team": len(stores) / teams,
            "share2": two, "pop": mean, "popcv": math.sqrt(var) / mean if mean else 0.0,
            "cash": float(getattr(engine, "starting_balance", 100000) or 100000)}


def vector(f: dict) -> list[float]:
    return [math.log(max(1, f["T"])) / math.log(1000), f["teams"] / 20.0, min(f["stores_per_team"], 5.0) / 5.0,
            f["share2"], min(f["pop"], 2000.0) / 2000.0, min(f["popcv"], 2.0) / 2.0, min(f["cash"], 200000.0) / 200000.0]
