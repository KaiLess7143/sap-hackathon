"""Deterministic k-NN selector over memory. No randomness; ties break by fixed pool priority."""
from __future__ import annotations

import math

from .features import vector

LIVE_WEIGHT = 3.0  # real games count more than simulated ones
UCB_C = 0.15
BANDWIDTH = 0.3   # records farther than ~this in feature space barely count
PRIOR, SHRINK = 0.5, 0.3  # far-away evidence is pulled to a neutral score


def _dist(a, b) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def scores(features: dict, records: list, pool, k: int = 5, mode: str = "final") -> dict:
    q = vector(features)
    out = {}
    n_all = max(1, len(records))
    for e in pool:
        rs = [r for r in records if r["plan"] == e]
        near = sorted(rs, key=lambda r: (_dist(q, vector(r["features"])), r.get("id", "")))[:k]
        if not near:
            out[e] = 0.5 + (UCB_C * 3 if mode == "practice" else 0.0)
            continue
        w = [(LIVE_WEIGHT if r.get("source") == "live" else 1.0) * math.exp(-_dist(q, vector(r["features"])) / BANDWIDTH) for r in near]
        s = (sum(wi * r["score"] for wi, r in zip(w, near)) + PRIOR * SHRINK) / (sum(w) + SHRINK)
        if mode == "practice":
            s += UCB_C * math.sqrt(math.log(n_all + 1) / (len(rs) + 1))
        out[e] = s
    return out


def select(features: dict, records: list, pool, k: int = 5, mode: str = "final") -> str:
    sc = scores(features, records, pool, k, mode)
    return max(pool, key=lambda e: (round(sc[e], 9), -list(pool).index(e)))
