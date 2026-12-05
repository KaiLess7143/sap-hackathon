"""Experts, lobbies and game helpers for the rule-bot MoE (numpy/stdlib only: the live bot imports this)."""
from __future__ import annotations

import math
import random

TEAMS = 20
TICKS = 500
HORIZONS = (100, 200, 300, 500, 800, 1000)  # playing_ticks sampled in training
HZ_DIM = 3


def seg_len(ticks: int) -> int:
    return max(10, ticks // 20)


def with_horizon(tokens, ticks: int, tick: int):
    """Appends [log(T)/log(1000), tick/T, remaining/T] to every token (router input)."""
    import numpy as np
    hz = np.asarray([math.log(ticks) / math.log(1000), tick / ticks, max(0, ticks - tick) / ticks], np.float32)
    return np.concatenate([tokens, np.tile(hz, (len(tokens), 1))], 1)
# 13 kept catalog strategies (R3) + the champion. Order is the router's output order.
EXPERTS = ("champion", "two_store", "bargain_hunter", "queue_jumper", "sniper", "value", "bigzone_fighter",
           "rival_reader", "monopoly_hunter", "adaptive_snipe", "margin_shield", "secure_first", "cash_fortress",
           "lean_jit")
K = len(EXPERTS)
HELD_OUT = ("style_switcher", "zone_portfolio", "fast_adaptive")  # never in training lobbies
BASE = ("strong", "adaptive", "multi_supplier", "high_bidder", "price_cutter", "supplier_hoarder",
        "dynamic_economist", "conservative_investor")
TRAIN_ROSTER = BASE + EXPERTS
HELD_OUT_SEEDS = tuple(range(5000, 5050)) + tuple(range(10000, 10050))
TRAIN_SEED0 = 20000

EVAL_LOBBIES = ("mixed", "crowd:champion", "crowd:sniper", "heldout")


def train_lobby(rng: random.Random) -> str:
    return rng.choice(["mixed", "mixed", "crowd:champion", "crowd:" + rng.choice(EXPERTS)])


def lobby_specs(kind: str, seed: int, agent_spec: str, teams: int = TEAMS) -> list[str]:
    """20 `raw:<style>` specs; the agent sits at seat seed % teams. The other 19 depend only on (kind, seed),
    so two agents played with the same (kind, seed) face identical fields.
    kinds: mixed | crowd:<style> (9 copies of one style) | heldout (3 copies of each held-out style)."""
    rng = random.Random(f"{kind}:{seed}")
    others: list[str] = []
    if kind.startswith("crowd:"):
        others = ["raw:" + kind[6:]] * 9
    elif kind == "heldout":
        others = ["raw:" + s for s in HELD_OUT for _ in range(3)]
    elif kind != "mixed":
        raise ValueError(kind)
    while len(others) < teams - 1:
        others.append("raw:" + rng.choice(TRAIN_ROSTER))
    rng.shuffle(others)
    seat = seed % teams
    return others[:seat] + [agent_spec] + others[seat:]
