"""Shared building blocks for strategies: demand model from public info,
store valuation for the auction, an incremental/snipe bidder, and a supply +
pricing "Operator" for PLAYING. All functions use only Ctx-public data.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Callable, Optional

from .harness import AuctionSnapshot, Ctx


def jround(x: float) -> int:
    return math.floor(x + 0.5)


# ------------------------------------------------------------------ demand
def customers_by_zone(ctx: Ctx, sid: int, assume_owned: bool = True) -> dict[int, int]:
    """Expected customers of store `sid` per zone next tick from public
    zone-stats (ratings + owners)."""
    out = {}
    m = ctx.map
    for zid in m.stores[sid].zone_ids:
        z = m.zones[zid]
        elig = [s for s in z.store_ids if ctx.owner(s) is not None or (assume_owned and s == sid)]
        tot = sum(ctx.rating(s) for s in elig)
        out[zid] = jround(z.population * ctx.rating(sid) / tot) if tot > 0 else 0
    return out


def willing_demand(ctx: Ctx, sid: int, price: float, cust: Optional[dict] = None) -> int:
    cust = cust if cust is not None else customers_by_zone(ctx, sid)
    R = ctx.reservation_price
    frac = max(0.0, 1 - price / R) if price > 0 else 1.0
    return sum(jround(jround(c * ctx.rules.demand_per_customer) * frac) for c in cust.values())


def best_price(ctx: Ctx, sid: int, unit_cost: float, cap: int, lo: int = 1, hi: Optional[int] = None,
               cust: Optional[dict] = None) -> int:
    """argmax_p (p - unit_cost) * min(willing(p), cap)."""
    cust = cust if cust is not None else customers_by_zone(ctx, sid)
    hi = hi or int(ctx.reservation_price)
    best, best_v = lo, -1e18
    for p in range(max(lo, 1), hi + 1):
        v = (p - unit_cost) * min(willing_demand(ctx, sid, p, cust), cap)
        if v > best_v:
            best, best_v = p, v
    return best


def sellers_in_zones(ctx: Ctx, sid: int) -> int:
    """Number of OTHER owned stores sharing any zone with sid (rough contestedness)."""
    m = ctx.map
    others = set()
    for zid in m.stores[sid].zone_ids:
        for s in m.zones[zid].store_ids:
            if s != sid and ctx.owner(s) is not None and ctx.owner(s) != ctx.team_id:
                others.add(s)
    return len(others)


def cheapest_cost(ctx: Ctx, qty: int = 1) -> float:
    """Effective unit cost of the cheapest supplier with free capacity, with
    the 5-tick-pays-4-deliveries markup (d/(d-1))."""
    d = max(2, ctx.max_duration)
    sups = sorted(ctx.suppliers(), key=lambda s: s["price"])
    for s in sups:
        if s["capacity"] - s["used"] >= qty:
            return s["price"] * d / (d - 1)
    return sups[-1]["price"] * d / (d - 1)


# --------------------------------------------------------------- valuation
class Valuer:
    """Expected profit of owning a store for the rest of the game.

    profit/tick ~= v_per_customer * marginal_customers, where marginal
    customers assumes equal ratings and an expected number of rival owners
    per zone (closed rounds known; unauctioned stores owned with prob p_own).
    """

    def __init__(self, v_per_customer: float = 8.5, ticks_factor: float = 0.96, p_own: Optional[float] = None,
                 dead_weight: float = 0.6):
        self.vpc = v_per_customer
        self.ticks_factor = ticks_factor
        self.p_own_fixed = p_own
        self.dead_weight = dead_weight

    def p_own(self, ctx: Ctx, snap: AuctionSnapshot) -> float:
        if self.p_own_fixed is not None:
            return self.p_own_fixed
        n_closed = len(snap.closed)
        n_left = len(ctx.map.stores) - n_closed
        slots = sum(max(0, ctx.max_stores - sum(1 for o in snap.owners.values() if o == t)) for t in ctx.team_ids)
        return min(1.0, slots / max(1, n_left))

    def marginal_customers(self, ctx: Ctx, sid: int, snap: AuctionSnapshot, mine: set[int]) -> float:
        m = ctx.map
        closed_stores = {c[0] for c in snap.closed}
        open_ids = {r.store_id for r in snap.open_rounds}
        p = self.p_own(ctx, snap)
        total = 0.0
        for zid in m.stores[sid].zone_ids:
            z = m.zones[zid]
            mine_n, rivals = 0, 0.0
            for s in z.store_ids:
                if s == sid:
                    continue
                if s in mine:
                    mine_n += 1
                elif s in snap.owners:
                    rivals += 1
                elif s in closed_stores:
                    pass  # closed unsold: never competes
                else:
                    rivals += p if s not in open_ids else p
            n_before = mine_n + rivals
            share_after = (mine_n + 1) / (n_before + 1)
            share_before = mine_n / n_before if n_before > 0 else (1.0 if mine_n else 0.0)
            total += z.population * (share_after - share_before)
        return total

    def value(self, ctx: Ctx, sid: int, snap: AuctionSnapshot, mine: Optional[set] = None) -> float:
        mine = set(ctx.my_stores) if mine is None else mine
        cust = self.marginal_customers(ctx, sid, snap, mine)
        shelf = ctx.map.stores[sid].shelf_capacity
        # sales/tick at ~40 price is ~0.58 * customers; shelf caps sales/tick
        cust = min(cust, shelf / 0.58)
        ticks = ctx.playing_ticks * self.ticks_factor
        return self.vpc * cust * ticks


# ------------------------------------------------------------------ bidding
class Bidder:
    """English-auction helper. `cap_fn(ctx, round, snap) -> max amount or None`.

    mode='incremental': respond whenever outbid, raising by `step_fn(high)`.
    mode='snipe': stay silent until `snipe_ms` before the deadline, then bid
                  high + step (re-snipes if still time).
    mode='jump': open with the full cap (single sealed-style bid).
    mode='late': silent until late_ms before the deadline, then incremental
                 (time-aware) - avoids early price discovery / escalation.
    time_aware: rounds have a hard deadline (no extension) and ~0.7 s per
        bid exchange, so small fixed steps time out long before the cap is
        reached; with time_aware the step grows so the cap is reachable
        before the deadline (proxy-bidding behaviour).
    """

    def __init__(self, cap_fn: Callable, mode: str = "incremental", step_fn: Optional[Callable] = None,
                 snipe_ms: int = 700, cooldown_ms: int = 500, time_aware: bool = True, exchange_ms: int = 700):
        self.time_aware = time_aware
        self.exchange_ms = exchange_ms
        self.late_ms = 3000          # mode='late': silent until 3 s before the deadline
        self.my_bid: dict[int, int] = {}   # round -> my last accepted amount
        self.cap_fn = cap_fn
        self.mode = mode
        self.step_fn = step_fn or (lambda h: max(1, int(h * 0.08) + 50))
        self.snipe_ms = snipe_ms
        self.cooldown = cooldown_ms
        self.last_sent = -10**9
        self.inflight_round = None

    def step(self, ctx: Ctx, snap: AuctionSnapshot):
        if len(ctx.my_stores) >= ctx.max_stores:
            return None
        if ctx.now_ms - self.last_sent < self.cooldown + 10:
            return None
        best = None
        for r in snap.open_rounds:
            if r.leader == ctx.team_id or self.my_bid.get(r.round_id, -1) >= r.high_bid:
                continue  # leading (possibly not yet visible in the stale snapshot)
            if r.ends_at_ms - ctx.now_ms < 60:  # cannot land in time
                continue
            if self.mode == "snipe" and r.ends_at_ms - ctx.now_ms > self.snipe_ms:
                continue
            if self.mode == "late" and r.ends_at_ms - ctx.now_ms > self.late_ms:
                continue
            cap = self.cap_fn(ctx, r, snap)
            if cap is None:
                continue
            cap = min(int(cap), ctx.balance)
            if cap <= r.high_bid:
                continue
            if self.mode == "jump":
                amt = cap
            else:
                step = self.step_fn(r.high_bid)
                if self.time_aware and self.mode in ("incremental", "late"):
                    exchanges = max(1.0, (r.ends_at_ms - ctx.now_ms - 300) / self.exchange_ms)
                    step = max(step, int((cap - r.high_bid) / exchanges))
                amt = min(cap, r.high_bid + step)
            amt = max(amt, 1)
            if best is None or cap - r.high_bid > best[2]:
                best = (r.round_id, amt, cap - r.high_bid)
        if best is None:
            return None
        self.last_sent = ctx.now_ms
        return best[0], best[1]

    def note_result(self, round_id: int, amount: int, ok: bool) -> None:
        if ok:
            self.my_bid[round_id] = amount


# ---------------------------------------------------------------- operator
class Operator:
    """Supply + pricing for PLAYING.

    price_fn(ctx, sid, unit_cost) -> int price.
    buffer: target deliveries = forecast sales * buffer (capped by shelf).
    premium: offered price above list (queue priority vs list-price bidders).
    """

    def __init__(self, price_fn: Callable, buffer: float = 1.08, premium: int = 0, min_order: int = 4,
                 cancel_stuck: bool = True, endgame: bool = True, headroom: float = 0.25,
                 stock_aware: bool = False):
        self.stock_aware = stock_aware
        self.headroom = headroom      # keep this fraction of a supplier's capacity as unseen-rival margin
        self.bad: dict[int, int] = {}  # supplier -> tick until which we avoid it (our contract got stuck)
        self.price_fn = price_fn
        self.buffer = buffer
        self.premium = premium
        self.min_order = min_order
        self.cancel_stuck = cancel_stuck
        self.endgame = endgame

    def run(self, ctx: Ctx) -> None:
        t, T = ctx.tick, ctx.playing_ticks
        live = ctx.my_contracts()
        if self.cancel_stuck:
            for c in live:
                if c.status == "QUEUED" and t > c.submitted_tick:
                    ctx.cancel_contract(c.id)
                    self.bad[c.supplier_id] = t + 2
            live = ctx.my_contracts()
        sups = sorted(ctx.suppliers(), key=lambda s: (s["price"], -(s["capacity"] - s["used"])))
        reserved = defaultdict(int)  # my queued qty per supplier
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick
        for sid in ctx.my_stores:
            unit_cost = cheapest_cost(ctx, 50)
            cust = customers_by_zone(ctx, sid)
            shelf = ctx.map.stores[sid].shelf_capacity
            if self.endgame and t >= T - 1:
                # last decision before final tick: leftover is worth min supplier price
                price = best_price(ctx, sid, ctx.min_supplier_price, max(1, ctx.my_stock(sid) + self._deliv(live, sid, t + 1)), cust=cust)
            else:
                price = self.price_fn(ctx, sid, unit_cost)
            price = max(1, int(price))
            W = willing_demand(ctx, sid, price, cust)   # supply is planned at the normal price
            actual = price
            if self.stock_aware and t < T - 1:
                avail = ctx.my_stock(sid) + self._deliv(live, sid, t + 1)
                if avail <= 0:
                    # nothing to sell next tick: price >= reservation -> willing demand 0
                    # -> no stockout penalty (manual: 'no willing demand -> zero adjustment')
                    actual = int(math.ceil(ctx.reservation_price))
                elif avail < W:
                    # scarce stock: raise price until willing demand ~ available stock
                    p2 = price
                    while p2 < ctx.reservation_price and willing_demand(ctx, sid, p2, cust) > avail:
                        p2 += 1
                    actual = p2
            if actual != ctx.my_price(sid):
                ctx.set_price(sid, actual)
            self._supply(ctx, sid, W, shelf, price, live, sups, reserved)

    @staticmethod
    def _deliv(live, sid, k):
        tot = 0
        for c in live:
            if c.store_id != sid:
                continue
            start = c.start_tick if c.status == "ACTIVE" else None
            if start is not None and start + 1 <= k <= c.end_tick:
                tot += c.quantity_per_tick
        return tot

    def _supply(self, ctx, sid, W, shelf, price, live, sups, reserved):
        t, T = ctx.tick, ctx.playing_ticks
        D = ctx.max_duration
        if t + 2 > T or W <= 0:
            return
        target = min(shelf, int(math.ceil(W * self.buffer)))
        deliv = defaultdict(int)
        for c in live:
            if c.store_id != sid:
                continue
            first = c.start_tick + 1 if c.status == "ACTIVE" else t + 2
            for k in range(max(first, t + 1), c.end_tick + 1):
                deliv[k] += c.quantity_per_tick
        carry = ctx.my_stock(sid)
        gaps = {}
        for k in range(t + 1, min(T, t + D) + 1):
            avail = carry + deliv[k]
            if k >= t + 2:
                gaps[k] = max(0, target - avail)
            st = min(shelf, avail)
            carry = st - min(W, st)
        k0 = t + 2
        if gaps.get(k0, 0) < max(self.min_order, 0.05 * W):
            return
        # choose duration: longest window whose min gap keeps >= 60% of gap(k0)
        best_d, best_q = None, 0
        for d in range(2, D + 1):
            ks = [k for k in range(t + 2, t + d + 1) if k <= T]
            if not ks or ks[-1] != t + d and t + d <= T:
                break
            q = min(gaps[k] for k in ks)
            if q < 0.6 * gaps[k0]:
                break
            best_d, best_q = d, q
        if best_d is None:
            return
        # past the end: prefer full duration (refund value counts in net worth)
        if t + best_d >= T:
            best_d = D
        q = best_q
        # cost check: effective cost per useful unit vs sale price
        useful = sum(1 for k in range(t + 2, t + best_d + 1) if k <= T)
        for s in sups:
            if q <= 0:
                break
            if self.bad.get(s["id"], -1) >= t:
                continue
            free = s["capacity"] - s["used"] - reserved[s["id"]] - int(self.headroom * s["capacity"])
            if free <= 0:
                continue
            take = min(q, free)
            offered = s["price"] + self.premium
            cost = offered * take * best_d
            # refund at end for ticks past T (ACTIVE from t+1): remaining = d - (T-(t+1))
            rem = max(0, best_d - (T - (t + 1)))
            refund = offered * take * rem * (100 - ctx.rules.contract_cancel_penalty_percent) / 100
            eff = (cost - refund) / max(1, take * useful)
            if eff >= price and useful < D - 1:
                continue
            if cost > ctx.balance:
                take = int(ctx.balance // (offered * best_d))
                if take < self.min_order:
                    return
                cost = offered * take * best_d
            cid = ctx.sign_contract(sid, s["id"], take, offered, best_d)
            if cid is not None:
                reserved[s["id"]] += take
                q -= take


# ---------------------------------------------------------------- pricing
def price_profit(offset: int = 0, floor_mult: float = 1.0):
    """Myopic profit-max price given current customer share, minus offset."""
    def fn(ctx, sid, unit_cost):
        shelf = ctx.map.stores[sid].shelf_capacity
        p = best_price(ctx, sid, unit_cost, shelf)
        return max(int(unit_cost * floor_mult) + 1, p - offset)
    return fn


def price_competitive(mono_offset: int = 0, comp_offset: int = 4):
    """Profit-max when alone in all zones (no price-rating effect), undercut
    by comp_offset when sharing a zone with another selling store."""
    def fn(ctx, sid, unit_cost):
        shelf = ctx.map.stores[sid].shelf_capacity
        p = best_price(ctx, sid, unit_cost, shelf)
        contested = sellers_in_zones(ctx, sid) > 0
        return max(int(unit_cost) + 2, p - (comp_offset if contested else mono_offset))
    return fn


def price_fixed(p: int):
    return lambda ctx, sid, unit_cost: p
