"""Live adapter for v6 agents (openspec/changes/deploy-live-moe).

`V6Agent` runs a MoE or expert checkpoint on CPU through interface.py (greedy over masked heads).
`LiveV6Bot` wraps a primary agent and a fallback rule bot behind the bot protocol `live.play` uses
(decide_auction / act_playing) and adds three things:
  * safe fallback: a capacity error, any exception, or two consecutive late decisions switch to the
    fallback for the rest of the game, and the failing decision is re-done by the fallback at once;
  * RTT calibration in LOBBY and a final "snipe" bid at `round end - delta - decision latency`
    (delta = max(40 ms, p99 RTT + 20 ms), design D2); regular bids only while the cooldown still
    expires before the snipe;
  * timing log: load time, per-decision latency, summary at the end.
Specs for `build_bot`: `moe:<ckpt>`, `expert:<ckpt>`, `rule:<style>`; fallback is a style name,
`rule:<style>` or `expert:<ckpt>` (default `champion`, else `multi_supplier`).
"""
from __future__ import annotations

import inspect
import statistics
import time
from typing import Callable, Optional

from . import interface
from .interface import BID_PASS, InterfaceCapacityError
from .simulator.rival_styles import STYLES, CatalogBot

MIN_DELTA_MS = 40
MARGIN_MS = 100  # extra gap between the last regular bid's cooldown and the snipe
LIVE_SUPPLY_BUFFER = 1.15  # supply / estimated demand for rule bots on the real server
DEFAULT_FALLBACK = "champion" if "champion" in STYLES else "multi_supplier"


def now_ms() -> int:
    return int(time.time() * 1000)


def percentile(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))] if s else 0.0


def measure_rtt(client, n: int = 20, path: str = "/game/state") -> list[float]:
    """Round-trip times in ms of n sequential GETs (run in LOBBY)."""
    out = []
    for _ in range(n):
        t = time.perf_counter()
        client.get(path)
        out.append((time.perf_counter() - t) * 1000)
    return out


def snipe_delta_ms(rtts: list[float]) -> float:
    return max(float(MIN_DELTA_MS), percentile(rtts, 0.99) + 20.0)


def call_prepare(agent, engine, client=None) -> None:
    """Invoke agent.prepare with (engine, client), (engine), or () based on its signature."""
    if not hasattr(agent, "prepare"):
        return
    try:
        params = list(inspect.signature(agent.prepare).parameters.values())
    except (TypeError, ValueError):
        agent.prepare(engine, client)
        return
    has_varargs = any(p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD) for p in params)
    if has_varargs or len(params) >= 2:
        agent.prepare(engine, client)
    elif len(params) == 1:
        agent.prepare(engine)
    else:
        agent.prepare()


def configure_open_bidding(agent, no_snipe: bool = False, avoid_teams=()) -> None:
    """Configure open-bidding and team avoidance without mutating custom non-CatalogBot attrs."""
    avoid = set(avoid_teams)
    if hasattr(agent, "set_open_bidding"):
        try:
            params = list(inspect.signature(agent.set_open_bidding).parameters.values())
        except (TypeError, ValueError):
            params = [None, None]
        has_varargs = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
        if has_varargs or len(params) >= 2:
            agent.set_open_bidding(no_snipe, avoid)
        elif len(params) == 1:
            agent.set_open_bidding(no_snipe)
        elif no_snipe:
            agent.set_open_bidding()
        if hasattr(agent, "set_avoid_teams"):
            agent.set_avoid_teams(avoid)
        elif hasattr(agent, "avoid_teams") and not (has_varargs or len(params) >= 2):
            agent.avoid_teams = avoid
        return
    if hasattr(agent, "configure_open_bidding"):
        agent.configure_open_bidding(no_snipe, avoid)
        return
    if hasattr(agent, "set_avoid_teams"):
        agent.set_avoid_teams(avoid)
    elif hasattr(agent, "avoid_teams"):
        agent.avoid_teams = avoid
    if no_snipe and isinstance(agent, CatalogBot):
        agent.cfg.update(timing="open", open_boost=False, jump_when_securing=False)


# ----------------------------------------------------------------------- model

class V6Agent:
    """Checkpoint policy as a bot: greedy argmax over legal choices, CPU, batch of one."""

    def __init__(self, model, kind: str, team_id: int):
        import torch
        self.torch, self.model, self.kind, self.team_id = torch, model.eval(), kind, team_id
        self.rival_memory = interface.RivalMemory()
        self.rival_names: dict[int, str] = {}

    @classmethod
    def load(cls, path: str, team_id: int) -> "V6Agent":
        import torch
        torch.set_num_threads(1)  # CPU only; the nets are tiny and the box is shared
        state = torch.load(path, map_location="cpu")
        if state.get("kind") == "moe":
            from .moe.model import MoEPolicy
            return cls(MoEPolicy.from_checkpoint(state), "moe", team_id)
        if state.get("kind") == "expert":
            from .experts.policy import ExpertPolicy
            return cls(ExpertPolicy.from_checkpoint(state), "expert", team_id)
        raise ValueError(f"checkpoint {path}: kind {state.get('kind')!r} is not 'moe' or 'expert'")

    def _argmax(self, engine, slot: int, masks: dict[str, list[bool]]) -> dict[str, int]:
        t = self.torch
        obs = interface.encode(engine, self.team_id, self.rival_memory, self.rival_names)
        flat = t.tensor([obs.flat], dtype=t.float32)
        slot_oh = t.zeros(1, interface.MAX_SLOTS)
        slot_oh[0, slot] = 1
        m = {h: t.tensor([v], dtype=t.bool) for h, v in masks.items()}
        with t.inference_mode():
            if self.kind == "moe":
                out = self.model(flat, slot_oh, t.tensor([obs.tokens], dtype=t.float32),
                                 t.tensor([obs.token_mask], dtype=t.bool), m)["log_probs"]
            else:
                raw = self.model(flat, slot_oh)
                out = {h: self.model.masked_logits(raw[h], m[h]) for h in m}
        return {h: int(v.argmax(-1)) for h, v in out.items()}

    def decide_auction(self, engine):
        tid = self.team_id
        store_mask = interface.auction_masks(engine, tid)["store"]
        if not any(store_mask):
            return None, None
        sid = self._argmax(engine, 0, {"store": store_mask})["store"]
        bid = self._argmax(engine, 0, {"bid": interface.bid_mask(engine, tid, sid)})["bid"]
        if bid == BID_PASS:
            return sid, None
        return sid, interface.bid_amounts(engine, tid, sid)[bid]

    def act_playing(self, engine) -> None:
        tid = self.team_id
        for slot, sid in enumerate(sorted(engine.teams[tid].owned_stores)[:interface.MAX_SLOTS]):
            masks = interface.playing_masks(engine, tid, sid)
            action = self._argmax(engine, slot, masks)
            interface.apply_playing(engine, tid, sid, action)  # re-encoded next store: state changed


def make_agent(spec: str, team_id: int):
    """`moe:<path>`, `expert:<path>`, `rule:<style>` or a bare style name."""
    kind, sep, rest = spec.partition(":")
    if sep and kind == "moe-rule":  # numpy router over the rule bots, no torch
        from .moe_rule.bot import load_bot
        return load_bot(rest, team_id)
    if sep and kind in ("moe", "expert"):
        return V6Agent.load(rest, team_id)
    name = rest if sep and kind == "rule" else spec
    if name not in STYLES:
        raise SystemExit(f"unknown agent {spec!r}; use moe:<ckpt>, expert:<ckpt>, rule:<style> or {sorted(STYLES)}")
    return STYLES[name](team_id)


# ------------------------------------------------------------------------ bot

class LiveV6Bot:
    """Primary agent + fallback, with deadline-aware auction timing. See module docstring."""
    timed = True

    def __init__(self, team_id: int, primary, fallback, log: Callable = print, clock: Callable = now_ms,
                 auction_budget_ms: float = 150.0, playing_budget_ms: float = 1500.0, load_s: float = 0.0,
                 fallback_name: str = ""):
        self.team_id, self.primary, self.fallback, self.log, self.clock = team_id, primary, fallback, log, clock
        self.auction_budget_ms, self.playing_budget_ms, self.load_s = auction_budget_ms, playing_budget_ms, load_s
        self.fallback_name = fallback_name or type(fallback).__name__
        self.fallback_reason: Optional[str] = None
        self.delta_ms = float(MIN_DELTA_MS)
        self.rtts: list[float] = []
        self.latency: dict[str, list[float]] = {"auction": [], "playing": []}
        self._late = 0
        self._sniped: set[int] = set()
        self.no_snipe = False
        self._seen: dict[int, tuple] = {}  # no_snipe: round id -> (leader, amount) already answered
        self._rival_memory, self._rival_names = None, {}

    # play() assigns these after construction; both agents need them for the encoder.
    @property
    def rival_memory(self):
        return self._rival_memory

    @rival_memory.setter
    def rival_memory(self, value):
        self._rival_memory = value
        for a in (self.primary, self.fallback):
            a.rival_memory = value

    @property
    def rival_names(self):
        return self._rival_names

    @rival_names.setter
    def rival_names(self, value):
        self._rival_names = value
        for a in (self.primary, self.fallback):
            a.rival_names = value

    @property
    def active(self):
        return self.fallback if self.fallback_reason else self.primary

    def switch_to_fallback(self, reason: str) -> None:
        if not self.fallback_reason:
            self.fallback_reason = reason
            self.log(f"fallback: {self.fallback_name} ({reason})")

    def set_open_bidding(self, no_snipe: bool = False, avoid_teams=()) -> None:
        """no_snipe: bid as soon as a round opens and answer every outbid, never above the bot's own cap."""
        self.no_snipe = no_snipe
        avoid = set(avoid_teams)
        for a in (self.primary, self.fallback):
            configure_open_bidding(a, no_snipe, avoid)

    # --------------------------------------------------------------- start-up

    def prepare(self, engine, client=None) -> None:
        """Capacity check, live supply sizing and RTT calibration; call once before the first auction round."""
        for a in (self.primary, self.fallback):  # game 1: 3% buffer left ~85% of demand supplied, rating fell
            if hasattr(a, "prepare"):
                call_prepare(a, engine, client)
            elif isinstance(a, CatalogBot) and "buffer" in a.cfg:
                a.cfg["buffer"] = max(a.cfg["buffer"], LIVE_SUPPLY_BUFFER)
        try:
            if isinstance(self.primary, V6Agent):  # rule bots do not use the fixed-size tensors
                interface.check_caps(engine)
        except InterfaceCapacityError as exc:
            self.switch_to_fallback(f"capacity: {exc}")
        if client is not None:
            self.rtts = measure_rtt(client)
            self.delta_ms = snipe_delta_ms(self.rtts)
            self.log(f"rtt ms: median={statistics.median(self.rtts):.1f} p99={percentile(self.rtts, .99):.1f} "
                     f"-> snipe delta={self.delta_ms:.0f} ms")
        self.log(f"model load {self.load_s * 1000:.0f} ms; agent={type(self.primary).__name__}"
                 f"{'' if not self.fallback_reason else ' (fallback active)'}")

    # ------------------------------------------------------------------ timing

    def _lead_ms(self) -> float:
        """How long before the snipe moment a decision must start."""
        lat = self.latency["auction"]
        return min(200.0, max(5.0, percentile(lat[-50:], 0.95) if lat else 20.0))

    def _snipe_at(self, r) -> float:
        return r.ends_at_ms - self.delta_ms - self._lead_ms()

    def _state(self, r):
        return (r.high_bid.team_id, r.high_bid.amount) if r.high_bid else None

    def _agent_snipe_ms(self) -> float | None:
        """Snipe window in ms when the active bot manages its own snipe timing."""
        cfg = getattr(self.active, "cfg", None)
        if isinstance(cfg, dict) and cfg.get("timing") == "snipe" and "snipe_ms" in cfg:
            return float(cfg["snipe_ms"])
        return None

    def _agent_timed(self):
        """The active bot when it decides itself when to look at the auction (Winner), else None."""
        return self.active if getattr(self.active, "live_auction", False) else None

    def auction_due(self, engine) -> bool:
        if self._agent_timed():
            return self._agent_timed().auction_due(engine)
        now = engine.now_ms
        snipe_ms = self._agent_snipe_ms()
        if snipe_ms is not None:
            rounds = [r for r in engine.open_rounds if now < r.ends_at_ms - 2]
            last = engine._last_bid_attempt.get(self.team_id, 0)  # noqa: SLF001
            cooled = now - last >= engine.rules.auction_bid_cooldown_ms
            due_snipe = any(
                r.id not in self._sniped and now >= r.ends_at_ms - snipe_ms
                and not (r.high_bid and r.high_bid.team_id == self.team_id)
                for r in rounds
            )
            if cooled and due_snipe:
                return True
            # Evaluate once on round open (for decision logs and tests with distant deadlines).
            return any(r.id not in self._seen and now < r.ends_at_ms - snipe_ms for r in rounds)
        if self.no_snipe:  # act on every new high bid / newly opened round, once our cooldown is over
            last = engine._last_bid_attempt.get(self.team_id, 0)  # noqa: SLF001
            return now - last >= engine.rules.auction_bid_cooldown_ms and any(
                now < r.ends_at_ms - 2 and self._seen.get(r.id, "new") != self._state(r)
                and not (r.high_bid and r.high_bid.team_id == self.team_id) for r in engine.open_rounds)
        rounds = [r for r in engine.open_rounds if now < r.ends_at_ms - 2]
        if any(r.id not in self._sniped and now >= self._snipe_at(r) for r in rounds):
            return True
        last = engine._last_bid_attempt.get(self.team_id, 0)  # noqa: SLF001
        cooled = now - last >= engine.rules.auction_bid_cooldown_ms
        # a regular bid is allowed only if its cooldown ends before the snipe
        room = lambda r: self._snipe_at(r) - now > engine.rules.auction_bid_cooldown_ms + MARGIN_MS  # noqa: E731
        return cooled and any(r.id not in self._sniped and room(r) for r in rounds)

    def wake_in(self, engine) -> float:
        """Seconds until the loop must look at the auction again (capped at the 0.2 s poll)."""
        if self._agent_timed():
            return self._agent_timed().wake_in(engine)
        if engine.phase != "AUCTION":
            return 0.2
        snipe_ms = self._agent_snipe_ms()
        if snipe_ms is not None:
            waits = [(r.ends_at_ms - snipe_ms) - engine.now_ms
                     for r in engine.open_rounds if r.id not in self._sniped]
            return min(0.2, max(0.001, min(waits) / 1000)) if waits else 0.2
        if self.no_snipe:
            return 0.2
        waits = [self._snipe_at(r) - engine.now_ms for r in engine.open_rounds if r.id not in self._sniped]
        return min(0.2, max(0.001, min(waits) / 1000)) if waits else 0.2

    # --------------------------------------------------------------- decisions

    def _run(self, kind: str, call: Callable, budget_ms: float, engine=None):
        """Primary first; on error or the second late decision in a row, the fallback does this one."""
        agent = self.active
        t = time.perf_counter()
        try:
            result = call(agent)
        except Exception as exc:  # noqa: BLE001 - any model error must not cost an action
            if agent is self.fallback:
                self.log(f"fallback agent failed on {kind}: {exc!r}")
                return None
            self.switch_to_fallback(f"{type(exc).__name__}: {exc}")
            return self._run(kind, call, budget_ms)
        ms = (time.perf_counter() - t) * 1000
        self.latency[kind].append(ms)
        if agent is self.primary and not self.fallback_reason:
            self._late = self._late + 1 if ms > budget_ms else 0
            if self._late >= 2:
                self.switch_to_fallback(f"two late {kind} decisions (last {ms:.0f} ms > {budget_ms:.0f} ms)")
        return result

    def decide_auction(self, engine):
        snipe_ms = self._agent_snipe_ms()
        if snipe_ms is not None:
            last = engine._last_bid_attempt.get(self.team_id, 0)  # noqa: SLF001
            cooled = engine.now_ms - last >= engine.rules.auction_bid_cooldown_ms
            for r in engine.open_rounds:
                self._seen[r.id] = self._state(r)
                if cooled and engine.now_ms >= r.ends_at_ms - snipe_ms:
                    self._sniped.add(r.id)
        else:
            for r in engine.open_rounds:
                if self._snipe_at(r) <= engine.now_ms:
                    self._sniped.add(r.id)
        result = self._run("auction", lambda a: a.decide_auction(engine), self.auction_budget_ms)
        result = result if result is not None else (None, None)
        if snipe_ms is None and self.no_snipe and result[1] is None:  # nothing to bid: do not re-decide until a round changes
            self._seen = {r.id: self._state(r) for r in engine.open_rounds}
        return result

    def act_playing(self, engine) -> None:
        self._run("playing", lambda a: a.act_playing(engine) or True, self.playing_budget_ms)
        ms = self.latency["playing"][-1] if self.latency["playing"] else 0.0
        self.log(f"tick={engine.tick} decision {ms:.1f} ms ({'fallback' if self.fallback_reason else 'primary'})")

    def summary(self) -> str:
        parts = [f"load {self.load_s * 1000:.0f} ms"]
        for kind, v in self.latency.items():
            if v:
                parts.append(f"{kind} n={len(v)} mean={statistics.mean(v):.1f} p95={percentile(v, .95):.1f} "
                             f"max={max(v):.1f} ms")
        parts.append(f"fallback={self.fallback_reason or 'no'}")
        return "; ".join(parts)


def build_bot(spec: str, team_id: int, fallback: str = DEFAULT_FALLBACK, log: Callable = print) -> LiveV6Bot:
    t = time.perf_counter()
    fb = make_agent(fallback, team_id)
    try:
        primary, reason = make_agent(spec, team_id), None
    except Exception as exc:  # noqa: BLE001 - a bad checkpoint must not keep us out of the game
        primary, reason = fb, f"load failed: {type(exc).__name__}: {exc}"
    bot = LiveV6Bot(team_id, primary, fb, log=log, load_s=time.perf_counter() - t,
                    fallback_name=fallback.partition(":")[2] if fallback.startswith("rule:") else fallback)
    if reason:
        bot.switch_to_fallback(reason)
    return bot
