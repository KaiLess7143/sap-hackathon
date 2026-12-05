"""RuleMoEBot: a router picks which rule bot acts, every `k` playing ticks (default max(10, T//20); the auction is one segment).

numpy only (no torch): `NumpyRouter` is the forward pass of moe_rule.train.RuleRouter (ContextEncoder + linear head),
loaded from an .npz. All experts are built once and keep their state; only the selected one emits actions.
Rule bots read everything from the engine (their only state is a bad-supplier memory), so no feeding is needed.
"""
from __future__ import annotations

import random

import numpy as np

from bot.training import interface
from bot.training.simulator.engine import AUCTION, PLAYING
from bot.training.simulator.rival_styles import STYLES
from bot.training.moe_rule.common import EXPERTS, K, seg_len, with_horizon


def _ln(x, w, b):
    m = x.mean(-1, keepdims=True)
    return (x - m) / np.sqrt(x.var(-1, keepdims=True) + 1e-5) * w + b


def _softmax(x, axis=-1):
    e = np.exp(x - x.max(axis, keepdims=True))
    return e / e.sum(axis, keepdims=True)


class NumpyRouter:
    """Mirrors ContextEncoder (pre-norm transformer, attention pooling) + head. `w`: state-dict arrays by name."""

    def __init__(self, w: dict, heads: int = 4):
        self.w = {k: np.asarray(v, np.float32) for k, v in w.items() if k != "names"}
        self.heads = heads
        self.layers = 1 + max(int(k.split(".")[3]) for k in self.w if k.startswith("encoder.blocks.layers."))
        self.names = [str(n) for n in w["names"]] if "names" in w else list(EXPERTS)

    @classmethod
    def load(cls, path: str) -> "NumpyRouter":
        with np.load(path, allow_pickle=False) as z:
            return cls({k: z[k] for k in z.files})

    def _context(self, tokens: np.ndarray, mask: np.ndarray) -> np.ndarray:
        w, H = self.w, self.heads
        x = tokens.astype(np.float32) @ w["encoder.proj.weight"].T + w["encoder.proj.bias"]
        d = x.shape[-1]
        bias = np.where(mask, 0.0, -1e30).astype(np.float32)  # key padding
        for i in range(self.layers):
            p = f"encoder.blocks.layers.{i}."
            h = _ln(x, w[p + "norm1.weight"], w[p + "norm1.bias"])
            qkv = h @ w[p + "self_attn.in_proj_weight"].T + w[p + "self_attn.in_proj_bias"]
            q, k, v = (a.reshape(-1, H, d // H) for a in np.split(qkv, 3, -1))
            att = _softmax(np.einsum("thd,shd->hts", q, k) / np.sqrt(d // H) + bias)
            o = np.einsum("hts,shd->thd", att, v).reshape(-1, d)
            x = x + o @ w[p + "self_attn.out_proj.weight"].T + w[p + "self_attn.out_proj.bias"]
            h = _ln(x, w[p + "norm2.weight"], w[p + "norm2.bias"])
            x = x + np.maximum(h @ w[p + "linear1.weight"].T + w[p + "linear1.bias"], 0) @ w[p + "linear2.weight"].T \
                + w[p + "linear2.bias"]
        x = _ln(x, w["encoder.norm.weight"], w["encoder.norm.bias"])
        s = np.where(mask, x @ w["encoder.query"], -1e30)
        return (_softmax(s)[:, None] * x).sum(0)

    def logits(self, tokens, mask) -> np.ndarray:
        return self._context(np.asarray(tokens), np.asarray(mask, bool)) @ self.w["head.weight"].T + self.w["head.bias"]


class RandomRouter:
    """Uniform router (behavior policy for the counterfactual labels)."""

    def logits(self, tokens, mask):
        return np.zeros(K, np.float32)


class RuleMoEBot:
    """Bot protocol: team_id, decide_auction(engine) -> (store_id, amount | None), act_playing(engine)."""

    def __init__(self, team_id: int, router, k: int | None = None, sample: bool = False, rng: random.Random | None = None,
                 temperature: float = 1.0, record: bool = True, safe: bool = False):
        self.team_id, self.router, self.k, self.sample = team_id, router, k, sample
        self.rng, self.temperature, self.record, self.safe = rng or random.Random(0), temperature, record, safe
        self.experts = [STYLES[n](team_id) for n in EXPERTS]
        self.rival_memory, self.rival_names = None, {}
        self.trace: list[dict] = []   # one entry per segment: tokens, mask, idx, phase, tick
        self.cur: int | None = None
        self._phase, self._seg = None, 0
        self.fallback_reason = None

    def configure_open_bidding(self, no_snipe: bool = False, avoid_teams=()) -> None:
        """Same switches as the rule bots (--no-snipe, --avoid-teams), applied to every expert."""
        for e in self.experts:
            e.avoid_teams = set(avoid_teams)
            if no_snipe:
                e.cfg.update(timing="open", open_boost=False, jump_when_securing=False)

    def due(self, engine) -> bool:
        """True when the next decision starts a new segment."""
        if engine.phase == AUCTION:
            return self._phase != AUCTION
        return self._phase != PLAYING or engine.tick - self._seg >= (self.k or seg_len(engine.playing_ticks))

    def _choose(self, engine, phase) -> int:
        try:
            obs = interface.encode(engine, self.team_id, self.rival_memory, self.rival_names)
            tok = with_horizon(np.asarray(obs.tokens, np.float32), engine.playing_ticks, engine.tick)
            mask = np.asarray(obs.token_mask, bool)
            logits = np.asarray(self.router.logits(tok, mask), np.float64)
            if self.sample:
                p = _softmax(logits / self.temperature)
                idx = int(self.rng.choices(range(len(p)), weights=p)[0])
            else:
                idx = int(logits.argmax())
        except Exception as exc:  # noqa: BLE001 - live: an unsupported map or a model error keeps the champion
            if not self.safe:
                raise
            if not self.fallback_reason:
                self.fallback_reason = f"router: {type(exc).__name__}: {exc}"
            tok = mask = None
            idx = 0
        if self.record:
            self.trace.append({"tokens": tok, "mask": mask, "idx": idx, "phase": phase, "tick": engine.tick})
        return idx

    def decide_auction(self, engine):
        if self.due(engine):
            self._phase, self.cur = AUCTION, self._choose(engine, AUCTION)
        return self.experts[self.cur].decide_auction(engine)

    def act_playing(self, engine) -> None:
        if self.due(engine):
            self._phase, self._seg = PLAYING, engine.tick
            self.cur = self._choose(engine, PLAYING)
        self.experts[self.cur].act_playing(engine)


def load_bot(path: str, team_id: int, k: int | None = None) -> RuleMoEBot:
    return RuleMoEBot(team_id, NumpyRouter.load(path), k=k, record=False, safe=True)
