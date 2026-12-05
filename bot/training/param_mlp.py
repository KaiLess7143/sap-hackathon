"""A small recurrent MLP that sets a catalog bot's numeric settings at every decision.

The bot keeps its rules and its identity (timing, selection, qualification rule);
only the numbers in `CatalogBot.cfg` move. A new network outputs exactly the
bot's own settings, so tuning starts from the untuned bot.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .rival_memory_features import FEATURE_COUNT, features
from .simulator.rival_styles import STYLES

STATE = 8
HIDDEN = 32

# name: (lowest, highest, integer)
BOUNDS = {
    "shade": (0.2, 1.0, False),
    "patience": (0.0, 2.0, False),
    "secure_frac": (0.4, 0.95, False),
    "margin_rounds": (0, 5, True),
    "reserve_frac": (0.02, 0.45, False),
    "max_bid_frac": (0.1, 1.0, False),
    "step_frac": (0.01, 0.25, False),
    "cheap_frac": (0.005, 0.1, False),
    "price_offset": (-12, 15, True),
    "premium": (0, 5, True),
    "buffer": (0.8, 1.25, False),
    "headroom": (0.0, 0.5, False),
    "qty_frac": (0.5, 1.0, False),
}
EXTRA = {
    "monopoly": {"monopoly_bonus": (0.0, 1.0, False), "max_rivals": (0.0, 2.0, False)},
    "bigzone": {"top_k": (2, 14, True)},
    "marginal": {},
}


@dataclass(frozen=True)
class Param:
    name: str
    low: float
    high: float
    default: float
    integer: bool


def param_space(bot_name: str) -> list[Param]:
    cfg = STYLES[bot_name](0).cfg
    bounds = {**BOUNDS, **EXTRA[cfg["selection"]]}
    return [Param(name, min(low, cfg[name]), max(high, cfg[name]), cfg[name], integer)
            for name, (low, high, integer) in bounds.items()]


class ParamMLP:
    """[features, h] -> tanh(32) -> (parameter offsets, next h)."""

    def __init__(self, space: list[Param], seed: int = 0):
        self.space = space
        rng = np.random.default_rng(seed)
        inputs, outputs = FEATURE_COUNT + STATE, len(space) + STATE
        self.w1 = rng.normal(0, 1 / np.sqrt(inputs), (HIDDEN, inputs))
        self.b1 = np.zeros(HIDDEN)
        self.w2 = np.zeros((outputs, HIDDEN))  # zero output layer: starts at the defaults
        self.b2 = np.zeros(outputs)
        self.h = np.zeros(STATE)

    def reset(self) -> None:
        self.h = np.zeros(STATE)

    def step(self, x) -> dict:
        hidden = np.tanh(self.w1 @ np.concatenate([x, self.h]) + self.b1)
        out = self.w2 @ hidden + self.b2
        k = len(self.space)
        self.h = np.tanh(out[k:])
        values = {}
        for p, z in zip(self.space, out[:k]):
            value = min(p.high, max(p.low, p.default + (p.high - p.low) * float(np.tanh(z))))
            values[p.name] = int(round(value)) if p.integer else value
        return values

    # -- flat weights for evolution strategies
    def _arrays(self):
        return self.w1, self.b1, self.w2, self.b2

    def get(self) -> np.ndarray:
        return np.concatenate([a.ravel() for a in self._arrays()])

    def set(self, flat) -> None:
        flat, offset = np.asarray(flat, dtype=float), 0
        for a in self._arrays():
            a[...] = flat[offset:offset + a.size].reshape(a.shape)
            offset += a.size
        if offset != flat.size:
            raise ValueError(f"expected {offset} weights, got {flat.size}")

    def save(self, path, bot_name: str, extra: dict | None = None) -> None:
        data = {"bot": bot_name, "params": [p.name for p in self.space], "features": FEATURE_COUNT,
                "weights": [round(float(v), 6) for v in self.get()], **(extra or {})}
        Path(path).write_text(json.dumps(data, separators=(",", ":")))

    @classmethod
    def load(cls, path) -> tuple["ParamMLP", str]:
        data = json.loads(Path(path).read_text())
        space = param_space(data["bot"])
        if data["params"] != [p.name for p in space] or data["features"] != FEATURE_COUNT:
            raise ValueError(f"{path}: parameters or features changed since it was tuned")
        net = cls(space)
        net.set(data["weights"])
        return net, data["bot"]


class TunedBot:
    """A catalog bot whose settings come from a ParamMLP. One instance per game."""

    def __init__(self, bot_name: str, team_id: int, net: ParamMLP):
        self.bot = STYLES[bot_name](team_id)
        self.team_id = team_id
        self.net = net
        self.net.reset()
        self.rival_memory = None  # same attribute names as live.py sets
        self.rival_names: dict[int, str] = {}

    def _update(self, engine) -> None:
        x = np.asarray(features(engine, self.team_id, self.rival_memory, self.rival_names))
        self.bot.cfg.update(self.net.step(x))

    def decide_auction(self, engine):
        self._update(engine)
        return self.bot.decide_auction(engine)

    def act_playing(self, engine) -> None:
        self._update(engine)
        self.bot.act_playing(engine)
