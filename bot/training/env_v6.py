"""Single-learner training environment on the v6 interface (train-strategy-experts D2, D5).

The learner acts through `interface.py` (observation, masked actions); rivals come from a roster of
rule styles, v5 checkpoints or caller-supplied bots. One decision = one auction moment, or one
owned-store slot in one playing tick.
"""
from __future__ import annotations

import random
from typing import Callable, Optional

from .interface import (Observation, apply_playing, auction_masks, bid_amounts, bid_mask, encode, playing_masks)
from .simulator.engine import AUCTION, FINISHED, PLAYING, Engine
from .simulator.map_loader import load_map
from .simulator.rival_styles import STYLES
from .simulator.rules import GameRules

NO_STORE_PENALTY = 300.0  # same convention as env.py
REWARD_SCALE = 1000.0
SLOW_MS, FAST_MS, FAST_WINDOW_MS = 1000, 250, 1000  # design D5


def auction_step_ms(engine: Engine) -> int:
    """Time to the next auction decision: 1000 ms, then 250 ms in the last 1000 ms of the open round(s)."""
    left = max((r.ends_at_ms - engine.now_ms for r in engine.open_rounds), default=SLOW_MS)
    if left > FAST_WINDOW_MS:
        return min(SLOW_MS, left - FAST_WINDOW_MS)
    return max(1, min(FAST_MS, left))


def collect_auction_requests(engine: Engine, bots) -> list[tuple[int, int, int]]:
    requests = []
    for b in bots:
        sid, amount = b.decide_auction(engine)
        r = engine.round_for_store(sid) if sid is not None else None
        if r and amount is not None:
            requests.append((b.team_id, r.id, amount))
    return requests


def submit_shuffled(engine: Engine, requests: list) -> None:
    engine.rng.shuffle(requests)
    for team_id, round_id, amount in requests:
        engine.submit_bid(team_id, round_id, amount)


class _V5Cache:
    """Loads each v5 checkpoint once per process (torch imported lazily)."""
    policies: dict = {}

    @classmethod
    def bot(cls, path: str, team_id: int, game_map):
        import torch
        from .checkpoint import validate_checkpoint
        from .compare import PolicyBot
        from .env import ActionSpaceSizes
        from .policy import SpiceRushPolicy
        if path not in cls.policies:
            state = torch.load(path, map_location="cpu")
            validate_checkpoint(state)
            sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
            validate_checkpoint(state, sizes=sizes, game_map=game_map)
            policy = SpiceRushPolicy(sizes)
            policy.load_state_dict(state["policy"])
            policy.eval()
            cls.policies[path] = policy
        return PolicyBot(team_id, cls.policies[path], "cpu")


def make_rival(spec, team_id: int, game_map):
    """`rule:<style>`, `v5:<checkpoint>`, a bot object (team_id is set on it) or a factory(team_id) -> bot."""
    if isinstance(spec, str):
        kind, _, arg = spec.partition(":")
        if kind == "rule" and arg in STYLES:
            return STYLES[arg](team_id)
        if kind == "v5" and arg:
            return _V5Cache.bot(arg, team_id, game_map)
        raise ValueError(f"bad rival spec {spec!r}; use rule:<style> or v5:<path>")
    if hasattr(spec, "decide_auction"):
        spec.team_id = team_id
        return spec
    return spec(team_id)


class SpiceRushV6Env:
    def __init__(self, roster: list, seed: int = 0, rules: Optional[GameRules] = None, starting_balance: int = 100_000,
                 playing_ticks: int = 50, teams: int = 20, game_map=None):
        if not roster:
            raise ValueError("roster needs at least one rival")
        self.roster, self.rules = roster, rules or GameRules(auction_round_duration_ms=10_000)
        self.starting_balance, self.playing_ticks, self.teams = starting_balance, playing_ticks, teams
        self.map = game_map or load_map()
        self.rng = random.Random(seed)
        self.engine: Optional[Engine] = None
        self.seat = 0
        self.memory_fn: Optional[Callable] = None  # (seat, rival team ids) -> (RivalMemory, {team: name}); league D2
        self.memory, self.names = None, None

    # ------------------------------------------------------------------ api
    def reset(self, seed: Optional[int] = None) -> tuple[Observation, dict]:
        game_seed = self.rng.getrandbits(32) if seed is None else seed
        self.seat = self.rng.randrange(self.teams)
        self.seed = game_seed
        self.engine = Engine(self.map, list(range(self.teams)), starting_balance=self.starting_balance,
                             playing_ticks=self.playing_ticks, rng=random.Random(game_seed), rules=self.rules)
        rivals = [t for t in range(self.teams) if t != self.seat]
        self.memory, self.names = self.memory_fn(self.seat, rivals) if self.memory_fn else (None, None)
        # roster shorter than the lobby is cycled
        self.bots = [make_rival(self.roster[i % len(self.roster)], t, self.map) for i, t in enumerate(rivals)]
        self._by_id = {b.team_id: b for b in self.bots}
        self._prev = self.engine.net_worth(self.seat)
        self._game = self._run()
        self._pending = next(self._game)
        return self._decision()

    def step(self, action: dict) -> tuple[Observation, float, bool, dict]:
        assert self.engine is not None and self._pending is not None, "call reset() first"
        try:
            self._pending = self._game.send(action)
        except StopIteration:
            self._pending = None
        e = self.engine
        nw = e.net_worth(self.seat)
        reward = (nw - self._prev) / REWARD_SCALE
        self._prev = nw
        if self._pending is not None:
            obs, info = self._decision()
            return obs, reward, False, info
        if not e.teams[self.seat].owned_stores:
            reward -= NO_STORE_PENALTY
        info = {"phase": e.phase, "net_worth": nw, "tick": e.tick, "seat": self.seat, "seed": self.seed,
                "classification": e.classification(self.seat)}
        return encode(e, self.seat, self.memory, self.names), reward, True, info

    # ------------------------------------------------------------- internals
    def _decision(self) -> tuple[Observation, dict]:
        e, kind = self.engine, self._pending
        info = {"phase": kind[0], "seat": self.seat, "seed": self.seed, "tick": e.tick, "slot": 0, "store_id": None}
        if kind[0] == AUCTION:
            info["masks"] = auction_masks(e, self.seat)
            info["bid_mask"] = lambda sid: bid_mask(e, self.seat, sid)
        else:
            sid = kind[1]
            info["store_id"] = sid
            info["slot"] = sorted(e.teams[self.seat].owned_stores).index(sid)
            info["masks"] = playing_masks(e, self.seat, sid)
        return encode(e, self.seat, self.memory, self.names), info

    def _auction_moment(self, action: Optional[dict]) -> None:
        e = self.engine
        requests = collect_auction_requests(e, self.bots)
        if action is not None and action["bid"] != 0:
            amount = bid_amounts(e, self.seat, action["store"])[action["bid"]]
            r = e.round_for_store(action["store"])
            if amount is not None and r:
                requests.append((self.seat, r.id, amount))
        submit_shuffled(e, requests)
        e.advance_auction(auction_step_ms(e))

    def _run(self):
        e, seat = self.engine, self.seat
        while e.phase == AUCTION:
            if not any(auction_masks(e, seat)["store"]):
                self._auction_moment(None)  # nothing legal to bid on: no decision to ask for
                continue
            action = yield (AUCTION,)
            self._auction_moment(action)
        while e.phase == PLAYING:
            order = list(e.teams)
            e.rng.shuffle(order)
            for t in order:
                if t != seat:
                    self._by_id[t].act_playing(e)
                    continue
                for sid in sorted(e.teams[seat].owned_stores):
                    action = yield (PLAYING, sid)
                    apply_playing(e, seat, sid, action)
            e.step_tick()
        assert e.phase == FINISHED
