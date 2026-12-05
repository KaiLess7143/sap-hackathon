"""Shared game loop and expert factory for the tournament and the playout labeler.

An "expert" is any object with `team_id`, `decide_auction(engine) -> (store_id, amount | None)`
and `act_playing(engine)`. Specs: `rule:<style>` (a rule bot from rival_styles.STYLES, played
through InterfaceBot so it only uses v1 actions) and `expert:<checkpoint>` (extension point).
"""
from __future__ import annotations

import copy
import random
import warnings

from ..interface import InterfaceBot
from ..simulator.engine import AUCTION, PLAYING, Engine
from ..simulator.map_loader import load_map
from ..simulator.rival_styles import STYLES
from ..simulator.rules import GameRules

TEAMS = 20
# Background roster for rule-bot seats (the roster used by the interface tests).
BACKGROUND_STYLES = ["strong", "adaptive", "multi_supplier", "high_bidder", "price_cutter", "supplier_hoarder",
                     "dynamic_economist", "zone_portfolio", "conservative_investor", "fast_adaptive"]


class UnknownExpert(ValueError):
    pass


def load_expert(checkpoint: str, team_id: int):
    """EXTENSION POINT for `expert:<checkpoint>`: return an object with team_id, decide_auction, act_playing
    (e.g. a trained MLP expert wrapped to emit v1 actions). Other code replaces this body."""
    raise NotImplementedError(f"trained experts are not wired in yet: expert:{checkpoint}")


def make_expert(spec: str, team_id: int):
    kind, _, name = spec.partition(":")
    if kind == "rule":
        if name not in STYLES:
            raise UnknownExpert(spec)
        return InterfaceBot(STYLES[name](team_id))
    if kind == "expert":
        return load_expert(name, team_id)
    raise UnknownExpert(spec)


def filter_specs(specs: list[str]) -> list[str]:
    """Drops unknown specs with a warning (NotImplementedError from expert: propagates)."""
    out = []
    for s in dict.fromkeys(specs):
        try:
            make_expert(s, 0)
        except UnknownExpert:
            warnings.warn(f"skipping unknown participant {s!r}")
            continue
        out.append(s)
    return out


class Game:
    """One 20-team game advanced one decision step at a time (an auction step or a playing tick).

    All randomness lives in `engine.rng`, so deepcopy(game) reproduces the future exactly.
    """
    _MAP = None

    def __init__(self, seed: int, specs: list[str], playing_ticks: int = 100, auction_step_ms: int = 1000,
                 auction_round_ms: int = 10000):
        if Game._MAP is None:
            Game._MAP = load_map()
        rng = random.Random(seed)
        self.engine = Engine(Game._MAP, list(range(len(specs))), starting_balance=100000,
                             playing_ticks=playing_ticks, rng=rng,
                             rules=GameRules(auction_round_duration_ms=auction_round_ms))
        self.specs = list(specs)
        self.bots = [make_expert(s, i) for i, s in enumerate(specs)]
        self.auction_step_ms = auction_step_ms

    @property
    def done(self) -> bool:
        return self.engine.phase not in (AUCTION, PLAYING)

    def step(self) -> None:
        e = self.engine
        if e.phase == AUCTION:
            requests = []
            for b in self.bots:
                sid, amount = b.decide_auction(e)
                r = e.round_for_store(sid)
                if r and amount is not None:
                    requests.append((b.team_id, r.id, amount))
            e.rng.shuffle(requests)
            for team_id, rid, amount in requests:
                e.submit_bid(team_id, rid, amount)
            e.advance_auction(self.auction_step_ms)
        else:
            for b in self.bots:
                b.act_playing(e)
            e.step_tick()

    def run(self) -> Engine:
        while not self.done:
            self.step()
        return self.engine

    def copy(self) -> "Game":
        """Deep copy sharing the immutable map."""
        return copy.deepcopy(self, {id(self.engine.map): self.engine.map})


def breakdown(engine: Engine) -> list[dict]:
    """Per-team money breakdown; asserts cash + inventory + refund == net worth."""
    rows = []
    for t in sorted(engine.teams):
        team = engine.teams[t]
        inv = sum(engine.store_stock[s] for s in team.owned_stores) * engine._min_supplier_price
        refund = sum(c.cancellation_value(engine.tick, engine.rules.contract_cancel_penalty_percent)
                     for c in team.contracts.values())
        nw = engine.net_worth(t)
        if team.balance + inv + refund != nw:
            raise AssertionError(f"net worth does not reconcile for team {t}")
        rows.append({"team": t, "net_worth": nw, "cash": team.balance, "inventory_value": inv,
                     "contract_refund": refund, "stores": len(team.owned_stores),
                     "qualified": engine.classification(t) is None})
    for r in rows:
        r["rank"] = 1 + sum((o["qualified"], o["net_worth"]) >= (r["qualified"], r["net_worth"])
                            for o in rows if o is not r)
    return rows
