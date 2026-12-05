"""Tournament harness: full SpiceRush games (timed auction + PLAYING) on the
validated sim-ref engine, with pluggable strategies.

Information model (what a strategy may look at) mirrors the real server:
  * auction: round snapshots broadcast at the 250 ms server poll (high bid,
    leader, deadline), seen by each team after its own network latency; a bid
    lands after the same latency; 500 ms cooldown enforced by the engine;
  * PLAYING: leaderboard (score, balance, totalRevenue for every team),
    zone-stats (rating + owner of every store), suppliers (price, capacity,
    usedCapacity = ACTIVE only), and private data for own stores/contracts.
Strategies get a `Ctx` object exposing ONLY those fields. (Python cannot
stop a strategy from reaching into ctx._g; don't — it would make results
meaningless.)

Plug-in API: subclass `Strategy` (see strategies.py), register it in
strategies.REGISTRY and reference it by name in a field spec.
"""
from __future__ import annotations

import bisect
import heapq
import os
import random
import sys
from dataclasses import dataclass, field
from typing import Optional

_SIM = os.environ.get("SIM_REF", "/Users/vic/Documents/hackathon sap/sim-ref")
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

from bot.training.simulator.engine import Engine  # noqa: E402
from bot.training.simulator.map_loader import GameMap, load_map  # noqa: E402
from bot.training.simulator.rules import GameRules  # noqa: E402

AUCTION, PLAYING, FINISHED = "AUCTION", "PLAYING", "FINISHED"


# ----------------------------------------------------------------- views
@dataclass(frozen=True)
class RoundView:
    round_id: int
    store_id: int
    high_bid: int          # 0 = no bid
    leader: Optional[int]  # team id or None
    ends_at_ms: int


@dataclass
class AuctionSnapshot:
    """What an SSE `auction` broadcast + public game/state tells a team."""
    time_ms: int
    version: int                           # bumps whenever anything visible changed
    open_rounds: list[RoundView]
    owners: dict[int, int]                 # store_id -> team (closed & won)
    closed: list[tuple[int, Optional[int], int]]  # (store_id, winner, price) in close order
    bidders_seen: dict[int, int]           # team -> number of accepted bids so far (public: leader changes)


@dataclass
class ContractView:
    id: int
    supplier_id: int
    store_id: int
    quantity_per_tick: int
    offered_price: int
    duration_ticks: int
    submitted_tick: int
    status: str
    start_tick: Optional[int]
    end_tick: int


class Ctx:
    """Per-team facade over the engine. Only public + own-team info."""

    def __init__(self, game: "Game", team_id: int):
        self._g = game
        self.team_id = team_id
        self.rng = random.Random(game.seed * 1009 + team_id)

    # ---- static
    @property
    def map(self) -> GameMap:
        return self._g.engine.map

    @property
    def rules(self) -> GameRules:
        return self._g.engine.rules

    @property
    def team_ids(self) -> list[int]:
        return list(self._g.engine.teams)

    @property
    def n_teams(self) -> int:
        return len(self._g.engine.teams)

    @property
    def playing_ticks(self) -> int:
        return self._g.engine.playing_ticks

    @property
    def max_duration(self) -> int:
        return self._g.engine.max_duration_ticks()

    @property
    def reservation_price(self) -> float:
        return self._g.engine._reservation_price

    @property
    def min_supplier_price(self) -> int:
        return self._g.engine._min_supplier_price

    @property
    def max_stores(self) -> int:
        return self._g.engine.max_stores_per_team

    # ---- dynamic public
    @property
    def phase(self) -> str:
        return self._g.engine.phase

    @property
    def tick(self) -> int:
        return self._g.engine.tick

    @property
    def now_ms(self) -> int:
        return self._g.now_ms

    @property
    def balance(self) -> int:
        return self._g.engine.teams[self.team_id].balance

    @property
    def my_stores(self) -> list[int]:
        return sorted(self._g.engine.teams[self.team_id].owned_stores)

    def owner(self, sid: int) -> Optional[int]:
        o = self._g.engine.store_owner[sid]
        return None if o == -1 else o

    def rating(self, sid: int) -> float:
        return self._g.engine.store_rating[sid]

    def stores_of(self, team: int) -> list[int]:
        return sorted(self._g.engine.teams[team].owned_stores)

    def leaderboard(self) -> list[dict]:
        e = self._g.engine
        return [dict(team=t, score=e.net_worth(t), balance=s.balance, revenue=s.total_revenue)
                for t, s in e.teams.items()]

    def suppliers(self) -> list[dict]:
        e = self._g.engine
        return [dict(id=s.id, price=s.price_per_unit, capacity=s.capacity_per_tick,
                     used=e.supplier_used_capacity[s.id]) for s in e.map.suppliers]

    # ---- own private
    def my_stock(self, sid: int) -> int:
        assert self.owner(sid) == self.team_id
        return self._g.engine.store_stock[sid]

    def my_price(self, sid: int) -> int:
        assert self.owner(sid) == self.team_id
        return self._g.engine.store_price[sid]

    def my_contracts(self, live_only: bool = True) -> list[ContractView]:
        out = []
        for c in self._g.engine.teams[self.team_id].contracts.values():
            if live_only and c.status not in ("QUEUED", "ACTIVE"):
                continue
            out.append(ContractView(c.id, c.supplier_id, c.store_id, c.quantity_per_tick, c.offered_price,
                                    c.duration_ticks, c.submitted_tick, c.status, c.start_tick, c.end_tick))
        return out

    # ---- actions
    def set_price(self, sid: int, price: int) -> bool:
        return self._g.engine.set_price(self.team_id, sid, int(price))

    def sign_contract(self, store_id: int, supplier_id: int, qty: int, offered: int, duration: int) -> Optional[int]:
        cid = self._g.engine.sign_contract(self.team_id, store_id, supplier_id, int(qty), int(offered), int(duration))
        if cid is not None:
            self._g.stats[self.team_id]["contracts"] += 1
        return cid

    def cancel_contract(self, cid: int) -> Optional[int]:
        c = self._g.engine.teams[self.team_id].contracts.get(cid)
        before = c.cancellation_value(self.tick, 0) if c is not None else 0
        r = self._g.engine.cancel_contract(self.team_id, cid)
        if r is not None:
            self._g.stats[self.team_id]["cancels"] += 1
            self._g.stats[self.team_id]["cancel_loss"] += before - r
        return r


class Strategy:
    """Base class. Override what you need; every hook is optional.

    auction_step(ctx, snap) -> None | (round_id, amount)
        Called every `step_ms` of virtual time during AUCTION with the latest
        snapshot this team can see. Return a bid to send (it lands after the
        team's latency). The engine enforces cooldown/validity; the result
        comes back via on_bid_result.
    on_playing_start(ctx)
        Once, phase PLAYING, tick 0 (before tick 1). Contracts allowed.
    on_tick(ctx)
        Each tick t = 0..playing_ticks-1, after the server finished tick t
        (t = 0: right after on_playing_start). Set prices / sign contracts.
    """
    name = "base"
    latency_ms: Optional[tuple[int, int]] = None   # override per-archetype (min, max)
    think_ms: int = 0                               # min gap between auction decisions (LLM agents are slow)

    def setup(self, ctx: Ctx) -> None:
        pass

    def auction_step(self, ctx: Ctx, snap: AuctionSnapshot):
        return None

    def on_bid_result(self, ctx: Ctx, round_id: int, amount: int, ok: bool, error: Optional[str]) -> None:
        pass

    def on_playing_start(self, ctx: Ctx) -> None:
        pass

    def on_tick(self, ctx: Ctx) -> None:
        pass


# ----------------------------------------------------------------- game
@dataclass
class TeamResult:
    team: int
    label: str
    net_worth: int
    rank: int                # competition rank (unclassified before DNQ, then score)
    classification: Optional[str]
    stores: list[int]
    paid: int
    revenue: int
    contracts: int
    cancels: int
    cancel_loss: int
    latency_ms: int


class Game:
    def __init__(self, game_map: GameMap, strategies: list[tuple[str, Strategy]], seed: int,
                 playing_ticks: int = 50, rules: Optional[GameRules] = None,
                 starting_balance: int = 100_000, latency_range=(30, 150), jitter_ms: int = 25,
                 step_ms: int = 50):
        self.seed = seed
        self.rng = random.Random(seed)
        n = len(strategies)
        self.labels = [lab for lab, _ in strategies]
        self.strats = [s for _, s in strategies]
        self.engine = Engine(game_map, list(range(n)), starting_balance=starting_balance,
                             playing_ticks=playing_ticks, rng=random.Random(seed ^ 0x5EED), rules=rules)
        self.ctxs = [Ctx(self, t) for t in range(n)]
        self.latency = []
        for s in self.strats:
            lo, hi = s.latency_ms or latency_range
            self.latency.append(self.rng.randint(lo, hi))
        self.jitter = jitter_ms
        self.step = step_ms
        self.now_ms = 0
        self.stats = {t: dict(contracts=0, cancels=0, paid=0, cancel_loss=0) for t in range(n)}

    # ---------------- auction
    def _snapshot(self, version: int, bidders_seen) -> AuctionSnapshot:
        e = self.engine
        rounds = [RoundView(r.id, r.store_id, r.high_bid.amount if r.high_bid else 0,
                            r.high_bid.team_id if r.high_bid else None, r.ends_at_ms) for r in e.open_rounds]
        owners = {sid: o for sid, o in enumerate(e.store_owner) if o != -1}
        closed = [(r.store_id, r.winner[0] if r.winner else None, r.winner[1] if r.winner else 0)
                  for r in sorted(e.auction_rounds.values(), key=lambda r: r.id) if r.status == "CLOSED"]
        return AuctionSnapshot(e.now_ms, version, rounds, owners, closed, dict(bidders_seen))

    def run_auction(self):
        e = self.engine
        poll = e.rules.auction_poll_interval_ms
        n = len(self.strats)
        for t, s in enumerate(self.strats):
            s.setup(self.ctxs[t])
        snaps: list[AuctionSnapshot] = []
        snap_times: list[int] = []
        bidders_seen = {t: 0 for t in range(n)}
        last_key = None
        version = 0
        pending: list = []  # heap (arrival_ms, seq, team, round_id, amount)
        seq = 0
        last_decision = [-10**9] * n
        T = 0

        def record():
            nonlocal last_key, version
            key = tuple((r.id, r.high_bid.amount if r.high_bid else 0) for r in e.open_rounds)
            if key != last_key:
                version += 1
                last_key = key
            snaps.append(self._snapshot(version, bidders_seen))
            snap_times.append(e.now_ms)

        record()
        guard = 0
        while e.phase == AUCTION:
            guard += 1
            if guard > 10_000_000:
                raise RuntimeError("auction did not terminate")
            T += self.step
            while pending and pending[0][0] <= T:
                arr, _, team, rid, amount = heapq.heappop(pending)
                if arr > e.now_ms:
                    e.advance_auction(arr - e.now_ms)
                if e.phase != AUCTION:
                    break
                ok = e.submit_bid(team, rid, amount)
                if ok:
                    bidders_seen[team] += 1
                self.now_ms = e.now_ms
                self.strats[team].on_bid_result(self.ctxs[team], rid, amount, ok, e.last_bid_error)
            if e.phase != AUCTION:
                break
            e.advance_auction(T - e.now_ms)
            self.now_ms = T
            if T % poll == 0:
                record()
            if e.phase != AUCTION:
                break
            order = list(range(n))
            self.rng.shuffle(order)
            for t in order:
                s = self.strats[t]
                if s.think_ms and T - last_decision[t] < s.think_ms:
                    continue
                lat = self.latency[t]
                vis_time = T - lat
                i = bisect.bisect_right(snap_times, vis_time) - 1
                if i < 0:
                    continue
                snap = snaps[i]
                bid = s.auction_step(self.ctxs[t], snap)
                if bid is not None:
                    last_decision[t] = T
                    rid, amount = bid
                    arrival = T + max(1, lat + self.rng.randint(-self.jitter, self.jitter))
                    seq += 1
                    heapq.heappush(pending, (arrival, seq, t, rid, int(amount)))
            if len(snaps) > 400:
                del snaps[:-200]
                del snap_times[:-200]
        for t in range(n):
            self.stats[t]["paid"] = sum(r.winner[1] for r in e.auction_rounds.values()
                                        if r.winner and r.winner[0] == t)

    # ---------------- playing
    def run_playing(self):
        e = self.engine
        n = len(self.strats)
        order = list(range(n))
        self.rng.shuffle(order)
        for t in order:
            self.strats[t].on_playing_start(self.ctxs[t])
        while e.phase == PLAYING:
            self.rng.shuffle(order)
            for t in order:
                self.strats[t].on_tick(self.ctxs[t])
            e.step_tick()

    def results(self) -> list[TeamResult]:
        e = self.engine
        rows = []
        for t in range(len(self.strats)):
            rows.append([t, e.net_worth(t), e.classification(t)])
        cls_order = {None: 0, "DNQ": 1, "DNS": 2, "DSQ": 3}
        ranked = sorted(rows, key=lambda r: (cls_order[r[2]], -r[1], self.rng.random()))
        rank_of = {r[0]: i + 1 for i, r in enumerate(ranked)}
        out = []
        for t, nw, cls in rows:
            out.append(TeamResult(t, self.labels[t], nw, rank_of[t], cls, sorted(e.teams[t].owned_stores),
                                  self.stats[t]["paid"], e.teams[t].total_revenue,
                                  self.stats[t]["contracts"], self.stats[t]["cancels"],
                                  self.stats[t]["cancel_loss"], self.latency[t]))
        return out

    def play(self) -> list[TeamResult]:
        self.run_auction()
        self.run_playing()
        return self.results()


_MAP_CACHE: dict = {}


def default_map() -> GameMap:
    if "default" not in _MAP_CACHE:
        _MAP_CACHE["default"] = load_map()
    return _MAP_CACHE["default"]
