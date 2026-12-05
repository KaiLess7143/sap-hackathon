"""Shared helpers for the supply/scoring research scripts.

Run any script from anywhere with:
    source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
    PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python <script>.py

The simulator in sim-ref/ is read-only and validated against the Java server.
"""
from __future__ import annotations

import math
import os
import sys

SIM_REF = "/Users/vic/Documents/hackathon sap/sim-ref"
if SIM_REF not in sys.path:
    sys.path.insert(0, SIM_REF)
os.environ.setdefault(
    "SPICERUSH_CONFIG_DIR",
    "/Users/vic/Documents/hackathon sap/SpiceRush/game-server/src/main/resources/config",
)

from bot.training.simulator.engine import Engine, PLAYING  # noqa: E402
from bot.training.simulator.map_loader import load_map  # noqa: E402
from bot.training.simulator.rules import GameRules  # noqa: E402


def java_refund(offered_price: int, qty: int, duration: int, start_tick, end_tick: int,
                current_tick: int, penalty_percent: int) -> int:
    """Literal port of ContractRefundCalculator.calculate (Java, lines 9-25)."""
    if start_tick is None and current_tick >= end_tick:
        return 0
    cost_per_tick = offered_price * qty
    original = cost_per_tick * duration
    remaining_ticks = duration
    if start_tick is not None:
        elapsed = current_tick - start_tick
        remaining_ticks = max(0, duration - elapsed)
    remaining_cost = cost_per_tick * remaining_ticks
    # Java: (rc / 100) * p + (rc % 100) * p / 100   (all long, truncating; rc >= 0)
    penalty = (remaining_cost // 100) * penalty_percent + (remaining_cost % 100) * penalty_percent // 100
    return max(0, min(original, remaining_cost - penalty))


def max_duration(playing_ticks: int, fraction: float = 0.1) -> int:
    """ContractService.java:84-85."""
    return max(1, min(playing_ticks, math.floor(playing_ticks * fraction)))


def make_engine(playing_ticks: int = 50, n_teams: int = 8, owners: dict | None = None,
                starting_balance: int = 100_000, rules: GameRules | None = None) -> Engine:
    """Engine already in PLAYING at tick 0 with stores assigned directly
    (auction bypassed). owners: {store_id: team_id}."""
    gm = load_map()
    eng = Engine(gm, list(range(n_teams)), starting_balance=starting_balance,
                 playing_ticks=playing_ticks, rules=rules)
    eng.phase = PLAYING
    eng.tick = 0
    for sid, tid in (owners or {}).items():
        eng.store_owner[sid] = tid
        eng.teams[tid].owned_stores.add(sid)
    return eng


def store_index(gm, name: str) -> int:
    for s in gm.stores:
        if s.name == name:
            return s.id
    raise KeyError(name)
