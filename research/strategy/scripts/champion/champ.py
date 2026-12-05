"""Champion strategy: every promising finding of docs 01-05 combined, each
component toggleable through a config dict (see DEFAULT and VARIANTS).

Builds on tournament/ (agent 05) without modifying it:
  * auction  = tournament.strategies.Adaptive (value + patience + DNQ safety +
               richest+1 ceiling) in snipe mode, with extra toggles;
  * PLAYING  = ChampOperator (new): refund cycle (cancel at endTick-1),
               tail durations, (R+c)/2 pricing, price shield, premium cap,
               contracts at tick 0;
  * ChampGame = harness.Game whose PLAYING order puts `fast` teams first
               (models "submit right after the tick event": queue FIFO tie-break).
"""
from __future__ import annotations

import math
import random
from collections import defaultdict
from typing import Optional

from tournament.common import Bidder, Valuer, best_price, customers_by_zone, sellers_in_zones, willing_demand
from tournament.harness import PLAYING, Game
from tournament.strategies import REGISTRY, Adaptive, _mine, _remaining

# ---------------------------------------------------------------- config
DEFAULT = dict(
    # 1. auction
    bid_mode="snipe",       # snipe | late | incremental
    snipe_ms=450,
    patience=1.0,           # 0 -> no V_alt discount
    secure_first=False,     # True -> always secure store #1 (cap secure_frac*V) = "secure-first"
    dnq_safety=True,        # scarcity rule for store #1 (doc 05 Adaptive)
    secure2=False,          # extend the scarcity rule to store #2
    scarcity="storeless_all",  # demand basis of the DNQ rule: storeless_all (every rival without a store)
                               # | storeless (only rivals seen bidding) | strong (doc 05) | active (open slots)
    snipe_bid="secure_cap",  # snipe amount: step (high+step) | secure_cap (full cap when the DNQ rule fires) | cap
    secure_frac=0.65,       # cap of a secured first store = secure_frac * V
    margin_rounds=2,        # DNQ rule fires when stores left after this round < rival demand + margin
    last_ditch=0,           # 0 stores and < this many rounds left -> bid up to balance-1000 (doc 01)
    reserve=15000,          # cash reserve per open slot (2 slots = 30k)
    shade=0.6,
    # 2. store selection
    selection="marginal",   # marginal (pop / expected owners) | monopoly (bonus) | bigzone (raw pop)
    # 3. pricing
    price="pstar",          # pstar = argmax (p-c)*willing ~ (R+c)/2 ; or an int (fixed)
    shield=True,            # price >= R when shelf empty, clearing price when scarce
    undercut=False,         # contested: p - min(12, round(L/18))
    # 4. supply
    premium=1,              # offered = list + premium (capped at next supplier's list)
    buffer=1.03,            # order = forecast willing demand * buffer
    fast=True,              # submit first after the tick event (FIFO tie-break)
    tick0=True,             # first contracts right when the auction ends (tick 0)
    headroom=0.25,          # keep this share of supplier capacity as margin for unseen queues
    # 5. refund cycle
    cycle=True,
    # 6. endgame
    endgame=True,           # no signing at t >= N-1, tail durations, last-tick pricing at c=18
)


def jround(x: float) -> int:
    return math.floor(x + 0.5)


# ---------------------------------------------------------------- operator
class ChampOperator:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.bad: dict[int, int] = {}

    # -- helpers
    def _last_delivery(self, c, T: int) -> int:
        """Last tick the contract will deliver under our policy."""
        if self.cfg["cycle"] and c.end_tick <= T - 1:
            return c.end_tick - 1          # cancelled after tick endTick-1
        return c.end_tick

    def _deliv(self, live, sid, k, T):
        tot = 0
        for c in live:
            if c.store_id != sid:
                continue
            first = c.start_tick + 1 if c.status == "ACTIVE" else None
            if first is not None and first <= k <= self._last_delivery(c, T):
                tot += c.quantity_per_tick
        return tot

    def unit_cost(self, ctx) -> float:
        D = max(2, ctx.max_duration)
        p = min(s["price"] for s in ctx.suppliers()) + self.cfg["premium"]
        if self.cfg["cycle"] and D >= 3:
            pen = ctx.rules.contract_cancel_penalty_percent / 100
            return p * (D - 2 * (1 - pen)) / (D - 2)
        return p * D / (D - 1)

    # -- main
    def run(self, ctx) -> None:
        cfg = self.cfg
        t = ctx.tick
        T = ctx.playing_ticks if cfg["endgame"] else 10**9
        Treal = ctx.playing_ticks
        R = ctx.reservation_price
        if t == 0 and not cfg["tick0"]:
            for sid in ctx.my_stores:          # still shield the empty shelf if enabled
                ctx.set_price(sid, int(math.ceil(R)) if cfg["shield"] else self._target_price(ctx, sid, T))
            return
        # 1. cancels: stuck queued contracts, refund cycle
        for c in ctx.my_contracts():
            if c.status == "QUEUED" and t > c.submitted_tick:
                ctx.cancel_contract(c.id)
                self.bad[c.supplier_id] = t + 2
            elif (cfg["cycle"] and c.status == "ACTIVE" and c.end_tick - 1 == t and c.end_tick <= Treal - 1):
                ctx.cancel_contract(c.id)
        live = ctx.my_contracts()
        sups = sorted(ctx.suppliers(), key=lambda s: (s["price"], -(s["capacity"] - s["used"])))
        reserved = defaultdict(int)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick
        for sid in ctx.my_stores:
            cust = customers_by_zone(ctx, sid)
            shelf = ctx.map.stores[sid].shelf_capacity
            if cfg["endgame"] and t >= Treal - 1:
                avail = max(1, ctx.my_stock(sid) + self._deliv(live, sid, t + 1, Treal))
                ctx.set_price(sid, best_price(ctx, sid, ctx.min_supplier_price, avail, cust=cust))
                continue
            price = self._target_price(ctx, sid, T, cust)
            W = willing_demand(ctx, sid, price, cust)
            actual = price
            if cfg["shield"]:
                avail = ctx.my_stock(sid) + self._deliv(live, sid, t + 1, Treal)
                if avail <= 0:
                    actual = int(math.ceil(R))
                elif avail < W:
                    p2 = price
                    while p2 < R and willing_demand(ctx, sid, p2, cust) > avail:
                        p2 += 1
                    actual = p2
            if actual != ctx.my_price(sid):
                ctx.set_price(sid, actual)
            self._supply(ctx, sid, W, shelf, price, live, sups, reserved, T, Treal)

    def _target_price(self, ctx, sid, T, cust=None):
        cfg = self.cfg
        if cfg["price"] == "pstar":
            p = best_price(ctx, sid, self.unit_cost(ctx), ctx.map.stores[sid].shelf_capacity, cust=cust)
        else:
            p = int(cfg["price"])
        if cfg["undercut"] and sellers_in_zones(ctx, sid) > 0:
            L = min(T, ctx.playing_ticks) - ctx.tick
            p -= min(12, jround(L / 18))
        return max(1, p)

    def _supply(self, ctx, sid, W, shelf, price, live, sups, reserved, T, Treal):
        cfg = self.cfg
        t = ctx.tick
        D = ctx.max_duration
        if D < 2 or t + 2 > T or W <= 0:
            return
        target = min(shelf, int(math.ceil(W * cfg["buffer"])))
        deliv = defaultdict(int)
        for c in live:
            if c.store_id != sid:
                continue
            first = c.start_tick + 1 if c.status == "ACTIVE" else t + 2
            for k in range(max(first, t + 1), self._last_delivery(c, Treal) + 1):
                deliv[k] += c.quantity_per_tick
        carry = ctx.my_stock(sid)
        gaps = {}
        horizon = min(T, t + D) if cfg["endgame"] else t + D
        for k in range(t + 1, horizon + 1):
            avail = carry + deliv[k]
            if k >= t + 2:
                gaps[k] = max(0, target - avail)
            st = min(shelf, avail)
            carry = st - min(W, st)
        k0 = t + 2
        if gaps.get(k0, 0) < max(4, 0.05 * W):
            return
        pen = ctx.rules.contract_cancel_penalty_percent / 100

        def window(d):
            """(useful delivery ticks, ticks refunded at the end) for a contract signed now."""
            end = t + d
            if cfg["endgame"] and end > Treal:     # still live at N: valued at cancel value
                ks = list(range(t + 2, Treal + 1))
                return ks, d - (Treal - (t + 1))
            if cfg["cycle"] and end <= Treal - 1 and d >= 3:
                return list(range(t + 2, end)), 2
            return list(range(t + 2, end + 1)), 0

        cands = []  # (cost per useful unit, d, q)
        for d in range(2, D + 1):
            ks, rem = window(d)
            if not ks or any(k not in gaps for k in ks):
                continue
            q = min(gaps[k] for k in ks)
            if q < 0.6 * gaps[k0]:
                continue
            cpu = (d - (1 - pen) * rem) / len(ks)
            cands.append(((round(cpu, 3), -d), d, q))
        if not cands:
            return
        cands.sort()
        # long games: prepay scales with d -> cheapest duration that the cash can fund (doc 03 §3)
        p0 = min(s["price"] for s in sups) + cfg["premium"]
        best = next((c for c in cands if c[2] * p0 * c[1] <= ctx.balance), cands[0])
        _, d, q = best
        ks, rem = window(d)
        useful = len(ks)
        prices = sorted({s["price"] for s in sups})
        for s in sups:
            if q <= 0:
                break
            if self.bad.get(s["id"], -1) >= t:
                continue
            free = s["capacity"] - s["used"] - reserved[s["id"]] - int(cfg["headroom"] * s["capacity"])
            if free < 4:
                continue
            take = min(q, free)
            nxt = [p for p in prices if p > s["price"]]
            offered = s["price"] + cfg["premium"]
            if nxt:
                offered = min(offered, nxt[0])     # never pay above the next supplier's list
            cost = offered * take * d
            eff = (cost - offered * take * rem * (1 - pen)) / max(1, take * useful)
            if eff >= price:
                continue
            if cost > ctx.balance:
                take = int(ctx.balance // (offered * d))
                if take < 4:
                    return
            cid = ctx.sign_contract(sid, s["id"], take, offered, d)
            if cid is not None:
                reserved[s["id"]] += take
                q -= take


# ---------------------------------------------------------------- auction
class ChampBidder(Bidder):
    """Bidder whose snipe amount can be the full cap (sealed first-price
    against other snipers: high+step only wins the arrival-order lottery)."""

    def __init__(self, *a, jump_fn=None, **kw):
        super().__init__(*a, **kw)
        self.jump_fn = jump_fn

    def step(self, ctx, snap):
        out = super().step(ctx, snap)
        if out is None or self.mode != "snipe" or self.jump_fn is None:
            return out
        rid, amt = out
        r = next(r for r in snap.open_rounds if r.round_id == rid)
        if self.jump_fn(r):
            cap = self.cap_fn(ctx, r, snap)
            if cap is not None:
                amt = max(amt, min(int(cap), ctx.balance))
        return rid, amt


class SelValuer(Valuer):
    def __init__(self, selection: str, **kw):
        super().__init__(**kw)
        self.selection = selection

    def value(self, ctx, sid, snap, mine=None):
        mine = set(ctx.my_stores) if mine is None else mine
        if self.selection == "bigzone":
            pop = sum(ctx.map.zones[z].population for z in ctx.map.stores[sid].zone_ids)
            return self.vpc * 0.5 * pop * ctx.playing_ticks * self.ticks_factor
        v = super().value(ctx, sid, snap, mine)
        if self.selection == "monopoly":
            # expected rivals in the worst zone (unauctioned stores owned with prob p_own)
            p = self.p_own(ctx, snap)
            closed = {c[0] for c in snap.closed}
            worst = 0.0
            for zid in ctx.map.stores[sid].zone_ids:
                riv = 0.0
                for s in ctx.map.zones[zid].store_ids:
                    if s == sid or s in mine:
                        continue
                    riv += 1 if s in snap.owners else (p if s not in closed else 0)
                worst = max(worst, riv)
            v *= 1.5 if worst <= 0.9 else 0.85
        return v


class Champion(Adaptive):
    name = "champ"

    def __init__(self, **over):
        cfg = dict(DEFAULT)
        cfg.update(over)
        self.cfg = cfg
        super().__init__(mode=cfg["bid_mode"], snipe_ms=cfg["snipe_ms"], patience=cfg["patience"],
                         reserve=cfg["reserve"], shade=cfg["shade"])
        self.valuer = SelValuer(cfg["selection"])
        self.securing: dict[int, bool] = {}
        old = self.bidder
        self.bidder = ChampBidder(self.cap, mode=old.mode, snipe_ms=old.snipe_ms, step_fn=old.step_fn,
                                  time_aware=old.time_aware, jump_fn=self._jump)
        self.op = ChampOperator(cfg)
        self.fast = cfg["fast"]
        self.margin_rounds = cfg["margin_rounds"]
        self.secure_frac = cfg["secure_frac"]

    def compute_cap(self, ctx, r, snap):
        cfg = self.cfg
        mine = _mine(ctx, snap)
        my_slots = ctx.max_stores - len(mine)
        if my_slots <= 0:
            return None
        self._update_strength(ctx, snap)
        patient = super(Adaptive, self).compute_cap(ctx, r, snap) or 0   # ValueBidder cap
        rem_after = len(_remaining(ctx, snap))
        V = self.valuer.value(ctx, r.store_id, snap, mine)
        budget = ctx.balance - self.reserve * my_slots
        cap = patient
        secure = False
        if not mine:
            if cfg["secure_first"]:
                secure = True
                cap = max(patient, min(budget + self.reserve, self.secure_frac * V))
            elif cfg["dnq_safety"]:
                demand = self.rival_demand(ctx, snap, patient)
                if rem_after < demand + self.margin_rounds or rem_after < self.margin_rounds:
                    cap = max(patient, min(budget + self.reserve, self.secure_frac * V))
                    secure = True
            if cfg["last_ditch"] and rem_after < cfg["last_ditch"]:
                cap = max(cap, ctx.balance - 1000)
                secure = True
        elif cfg["secure2"]:
            strong = self.strong_rival_slots(ctx, snap, max(2000, 0.5 * patient))
            if rem_after < strong + self.margin_rounds:
                cap = max(patient, min(budget, 0.6 * V))
                secure = True
        self.securing[r.round_id] = secure
        richest = 0
        for row in ctx.leaderboard():
            t = row["team"]
            if t != ctx.team_id and sum(1 for o in snap.owners.values() if o == t) < ctx.max_stores:
                richest = max(richest, row["balance"])
        return max(0, min(cap, richest + 1, ctx.balance))

    def _jump(self, r):
        sb = self.cfg["snipe_bid"]
        return sb == "cap" or (sb == "secure_cap" and self.securing.get(r.round_id, False))

    def rival_demand(self, ctx, snap, patient):
        """Rival demand for the remaining stores, per cfg['scarcity']."""
        basis = self.cfg["scarcity"]
        if basis == "strong":
            return self.strong_rival_slots(ctx, snap, max(2000, 0.5 * patient))
        if basis == "active":
            return self._active_rival_slots(ctx, snap)
        # storeless: active rivals (seen bidding recently, or not yet silent) that own no store
        n_closed = len(snap.closed)
        cnt = 0
        for t in ctx.team_ids:
            if t == ctx.team_id or any(o == t for o in snap.owners.values()):
                continue
            if basis == "storeless":
                la = self.last_active.get(t)
                if (la is None and n_closed >= 4) or (la is not None and n_closed - la > 6):
                    continue
            cnt += 1          # basis 'storeless_all': every rival without a store counts
        return cnt

    # PLAYING
    def on_playing_start(self, ctx):
        self.op.run(ctx)

    def on_tick(self, ctx):
        if ctx.tick == 0:
            return
        self.op.run(ctx)


class ChampGame(Game):
    """PLAYING order: strategies with `fast=True` act first after each tick
    (random among themselves), then the rest in random order."""

    def _order(self):
        n = len(self.strats)
        fast = [t for t in range(n) if getattr(self.strats[t], "fast", False)]
        slow = [t for t in range(n) if t not in fast]
        self.rng.shuffle(fast)
        self.rng.shuffle(slow)
        return fast + slow

    def run_playing(self):
        e = self.engine
        for t in self._order():
            self.strats[t].on_playing_start(self.ctxs[t])
        while e.phase == PLAYING:
            for t in self._order():
                self.strats[t].on_tick(self.ctxs[t])
            e.step_tick()


# ---------------------------------------------------------------- variants
VARIANTS: dict[str, dict] = {
    "champ": {},
    # 1 auction
    "a:doc05_rule": dict(scarcity="strong", snipe_bid="step", secure_frac=0.85),   # champion v1 = adaptive_snipe rule
    "a:strong_rule": dict(scarcity="strong"),
    "a:storeless_active": dict(scarcity="storeless"),
    "a:step_snipe": dict(snipe_bid="step"),
    "a:cap_snipe_always": dict(snipe_bid="cap"),
    "a:no_dnq_safety": dict(dnq_safety=False),
    "a:secure_first": dict(secure_first=True, patience=0.0),
    "a:secure_frac50": dict(secure_frac=0.5),
    "a:secure_frac85": dict(secure_frac=0.85),
    "a:secure2": dict(secure2=True),
    "a:no_patience": dict(patience=0.0),
    "a:late": dict(bid_mode="late"),
    "a:incremental": dict(bid_mode="incremental"),
    "a:snipe250": dict(snipe_ms=250),
    "a:snipe700": dict(snipe_ms=700),
    "a:reserve7k": dict(reserve=7500),
    "a:reserve25k": dict(reserve=25000),
    # 2 selection
    "s:monopoly": dict(selection="monopoly"),
    "s:bigzone": dict(selection="bigzone"),
    # 3 pricing
    "p:33": dict(price=33),
    "p:38": dict(price=38),
    "p:42": dict(price=42),
    "p:45": dict(price=45),
    "p:50": dict(price=50),
    "p:no_shield": dict(shield=False),
    "p:undercut": dict(undercut=True),
    # 4 supply
    "q:premium0": dict(premium=0),
    "q:premium2": dict(premium=2),
    "q:buffer1.00": dict(buffer=1.00),
    "q:buffer1.10": dict(buffer=1.10),
    "q:not_fast": dict(fast=False),
    "q:no_tick0": dict(tick0=False),
    "q:headroom0": dict(headroom=0.0),
    # 5 refund cycle
    "r:no_cycle": dict(cycle=False),
    # 6 endgame
    "e:no_endgame": dict(endgame=False),
}
# champion v1 (before the 20-team DNQ fix) as a standalone probe
VARIANTS["champ_v1"] = VARIANTS["a:doc05_rule"]


def make(label: str):
    """Factory: champion variants ('champ', 'p:33', ...) or any tournament strategy."""
    if label in VARIANTS:
        s = Champion(**VARIANTS[label])
        s.name = label
        return s
    if label.startswith("champ{") and label.endswith("}"):
        kv = dict(x.split("=") for x in label[6:-1].split(";") if x)
        conv = {k: (type(DEFAULT[k])(v) if not isinstance(DEFAULT[k], bool) else v == "1") for k, v in kv.items()}
        return Champion(**conv)
    return REGISTRY[label]()
