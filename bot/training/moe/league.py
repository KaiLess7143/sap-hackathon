"""League for MoE training (openspec/changes/train-moe-league, task 1.1).

Rival specs are strings: `rule:<style>`, `v5:<checkpoint>` (old PPO, rival only), `expert:<checkpoint>` (v6 MLP) and
`moe:<checkpoint>` (v6 MoE snapshot or another combination). The sampler draws every rival seat from four pools
(MoE 40%, experts 30%, rule bots 20%, others 10%) and refuses styles listed as held out by `evaluate-candidates`.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..interface import RIVAL_STAT_FIELDS, RivalMemory
from ..simulator.rival_styles import STYLES

DEFAULT_MIX = {"moe": 0.4, "expert": 0.3, "rule": 0.2, "other": 0.1}
HELD_OUT_PATH = Path(__file__).resolve().parents[1] / "configs" / "eval" / "held_out_styles.yaml"


class HeldOutError(SystemExit):
    """Training must not start: a held-out style is in the roster, or the list is missing in --final mode."""


def load_held_out(path=HELD_OUT_PATH, final: bool = False) -> set[str]:
    """Styles Jerry's `evaluate-candidates` publishes (a YAML list, or a mapping with key `styles`).

    A missing file is fatal with `final=True` and a warning otherwise (the list has not been published yet).
    """
    import yaml
    p = Path(path)
    if not p.exists():
        if final:
            raise HeldOutError(f"--final needs the held-out style list, but {p} does not exist "
                               "(published by openspec/changes/evaluate-candidates, task 1.2)")
        print(f"WARNING: {p} not found; held-out styles are NOT excluded (fine for smoke runs, not for --final)")
        return set()
    data = yaml.safe_load(p.read_text())
    styles = data.get("styles", data.get("held_out_styles")) if isinstance(data, dict) else data
    if not isinstance(styles, list) or not styles:
        raise HeldOutError(f"{p} has no style list (expected a YAML list or a `styles:` list)")
    return {str(s).removeprefix("rule:") for s in styles}


def spec_kind(spec: str) -> str:
    return spec.partition(":")[0]


def spec_name(spec: str) -> str:
    """Style or checkpoint stem: `rule:champion` -> champion, `expert:/x/strong.pt` -> strong."""
    arg = spec.partition(":")[2]
    return Path(arg).stem if spec_kind(spec) != "rule" else arg


def check_specs(specs: list[str], held_out: set[str]) -> None:
    """Refuses unknown specs and any rule bot or expert named after a held-out style."""
    for s in specs:
        kind, _, arg = s.partition(":")
        if kind not in ("rule", "v5", "expert", "moe") or not arg:
            raise HeldOutError(f"bad rival spec {s!r}; use rule:<style>, v5:<path>, expert:<path> or moe:<path>")
        if kind == "rule" and arg not in STYLES:
            raise HeldOutError(f"unknown rule style in {s!r}; choose from {sorted(STYLES)}")
        if kind in ("rule", "expert") and spec_name(s) in held_out:
            raise HeldOutError(f"held-out style {spec_name(s)!r} is in the roster ({s}); remove it, the list is "
                               "owned by evaluate-candidates")


@dataclass
class StylePool:
    """Per-label statistics recorded from simulated games; feeds the synthetic cross-game memory (design D2)."""
    stats: dict[str, dict] = field(default_factory=dict)

    def merge(self, other: dict[str, dict]) -> None:
        for label, s in other.items():
            mine = self.stats.setdefault(label, {k: 0 for k in RIVAL_STAT_FIELDS})
            for k, v in s.items():
                mine[k] = max(mine[k], v) if k == "max_bid" else mine[k] + v

    def memory(self, labels: dict[int, str], rng: random.Random, new_prob: float = 0.25):
        """Fake teamName + stats for each rival. A rival gets the recorded history of its label scaled to a random
        number of past games; with `new_prob`, or when nothing is recorded yet, it is a new team."""
        names, memory = {}, RivalMemory()
        for team, label in labels.items():
            names[team] = f"{label}~{team}"
            s = self.stats.get(label)
            if not s or not s["games"] or rng.random() < new_prob:
                continue
            n = rng.randint(1, 10)
            f = n / s["games"]
            jit = lambda: rng.uniform(0.8, 1.2)  # noqa: E731
            memory.stats[names[team]] = {
                "games": n, "first_store_bid": s["first_store_bid"] * f * jit(), "max_bid": s["max_bid"] * jit(),
                "stores_won": s["stores_won"] * f * jit(), "final_score": s["final_score"] * f * jit(),
                "qualified": min(n, s["qualified"] * f * jit())}
        return memory, names


class LeagueSampler:
    """Draws a roster of rival specs; own MoE snapshots (paths) join the `moe` pool as they are saved."""

    def __init__(self, rules: list[str], experts: list[str], others: list[str], moes: list[str],
                 mix: Optional[dict] = None, held_out: Optional[set] = None, max_snapshots: int = 8,
                 seed: int = 0, snapshot_share: float = 0.7):
        self.held_out = held_out or set()
        check_specs(rules + experts + others + moes, self.held_out)
        self.pools = {"rule": list(rules), "expert": list(experts), "other": list(others), "moe": list(moes)}
        self.snapshots: list[str] = []
        self.mix = {**DEFAULT_MIX, **(mix or {})}
        self.max_snapshots, self.snapshot_share = max_snapshots, snapshot_share
        self.rng = random.Random(seed)
        if not any(self._pool(c) for c in self.mix):
            raise ValueError("league has no rivals at all: configure rules, experts, others or moes")

    def _pool(self, category: str) -> list[str]:
        return self.pools[category]

    def add_snapshot(self, spec: str) -> None:
        self.snapshots.append(spec)
        del self.snapshots[:-self.max_snapshots]

    def _moe(self) -> Optional[str]:
        """Other combinations and own past snapshots; snapshots dominate once they exist."""
        if self.snapshots and (not self.pools["moe"] or self.rng.random() < self.snapshot_share):
            return self.rng.choice(self.snapshots)
        return self.rng.choice(self.pools["moe"]) if self.pools["moe"] else None

    def category_weights(self) -> dict[str, float]:
        """Mix renormalised over the pools that have members (the 40/30/20/10 split holds once all four are filled)."""
        w = {c: p for c, p in self.mix.items() if (self._pool(c) or (c == "moe" and self.snapshots))}
        total = sum(w.values())
        return {c: p / total for c, p in w.items()}

    def sample(self, n: int) -> list[str]:
        w = self.category_weights()
        cats, probs = list(w), list(w.values())
        out = []
        for _ in range(n):
            c = self.rng.choices(cats, probs)[0]
            out.append(self._moe() if c == "moe" else self.rng.choice(self.pools[c]))
        return out


def label_of(spec: str) -> str:
    """Style label for the auxiliary head and the synthetic memory; every MoE snapshot shares one label."""
    return "moe" if spec_kind(spec) == "moe" else f"{spec_kind(spec)}:{spec_name(spec)}"


class LabelIndex:
    """Stable label -> id map for the style head (id num_styles-1 collects overflow)."""

    def __init__(self, num_styles: int = 16):
        self.num_styles, self.ids = num_styles, {}

    def __call__(self, label: str) -> int:
        return self.ids.setdefault(label, min(len(self.ids), self.num_styles - 1))


_MODELS: dict = {}  # per-process cache: checkpoint path -> loaded rival model


def rival_factory(spec: str):
    """What `env_v6.make_rival` accepts: the spec itself for rule/v5, else a factory(team_id) -> bot (greedy V6Agent)."""
    kind = spec_kind(spec)
    if kind in ("rule", "v5"):
        return spec
    path = spec.partition(":")[2]

    def make(team_id: int):
        from ..live_v6 import V6Agent
        if path not in _MODELS:
            _MODELS[path] = V6Agent.load(path, team_id).model
        return V6Agent(_MODELS[path], kind, team_id)
    return make
