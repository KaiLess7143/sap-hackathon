"""Online rival tracker using ONLY public per-tick data (leaderboard +
zone-stats) plus our own private store data.

Per tick t (call observe(ctx) once after tick t completed):
  * revenue_t[team]   = delta totalRevenue                     (exact)
  * spend_t[team]     = revenue_t - delta balance              (exact: contract
                        payments minus cancellation refunds; no other cash
                        flow exists in PLAYING)
  * stock_value[team] = score - balance = inventory*minSupplierPrice +
                        live-contract refund value              (exact)
  * dead stores       = rating delta == -0.04 exactly (willing demand, zero
                        sales: never stocked / no price)
  * zone average price z (sales-weighted) from OUR single-zone store in z:
        d_rating = f_fill + 0.05*(avg - p)/avg  ->  avg = p / (1 - (d - f)/0.05)
    where f_fill is known exactly (we know our sold & willing demand).
  * rival price for a single-zone rival store s in a zone with known avg:
        p_s = avg * (1 - (d_s - f_s)/0.05),  f_s in [-0.04, +0.004] unknown;
    pick f_s so that p_s * sold_s(p_s, f_s) best matches the rival team's
    revenue (single-store rivals: exact up to rounding; 2-store rivals:
    joint grid if both stores are observable, else assume f = +0.004).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Optional

from .common import customers_by_zone, jround


class RivalTracker:
    def __init__(self):
        self.prev_lb: Optional[dict] = None
        self.prev_ratings: Optional[dict] = None
        self.prev_stock: dict[int, int] = {}
        self.revenue = defaultdict(list)
        self.spend = defaultdict(list)
        self.stock_value = defaultdict(list)
        self.zone_avg: dict[int, float] = {}
        self.price_est: dict[int, float] = {}      # rival store -> latest price estimate
        self.dead: set[int] = set()
        self._zero_streak: dict[int, int] = defaultdict(int)
        self.history: list[dict] = []              # per tick: {store: est}

    # ------------------------------------------------------------------
    def _fill_adj(self, ctx, sold, willing):
        if willing <= 0:
            return 0.0
        gap = sold / willing - ctx.rules.fulfillment_target
        return gap * (ctx.rules.fulfillment_reward_scale if gap >= 0 else ctx.rules.stockout_penalty_scale)

    def _willing_at(self, ctx, sid, price, ratings):
        """Willing demand of store sid at `price` using ratings snapshot."""
        m = ctx.map
        R = ctx.reservation_price
        frac = max(0.0, 1 - price / R) if price > 0 else 1.0
        tot = 0
        per_zone = {}
        for zid in m.stores[sid].zone_ids:
            z = m.zones[zid]
            elig = [s for s in z.store_ids if ctx.owner(s) is not None]
            tr = sum(ratings[s] for s in elig)
            cust = jround(z.population * ratings[sid] / tr) if tr > 0 else 0
            w = jround(jround(cust * ctx.rules.demand_per_customer) * frac)
            per_zone[zid] = w
            tot += w
        return tot, per_zone

    def _my_deliveries(self, ctx, sid, t):
        tot = 0
        for c in ctx.my_contracts(live_only=False):
            if c.store_id == sid and c.start_tick is not None and c.start_tick + 1 <= t <= c.end_tick:
                tot += c.quantity_per_tick
        return tot

    # ------------------------------------------------------------------
    def observe(self, ctx) -> None:
        t = ctx.tick
        lb = {r["team"]: r for r in ctx.leaderboard()}
        ratings = {s.id: ctx.rating(s.id) for s in ctx.map.stores}
        if self.prev_lb is not None and t >= 1:
            for team, r in lb.items():
                p = self.prev_lb[team]
                rev = r["revenue"] - p["revenue"]
                self.revenue[team].append(rev)
                self.spend[team].append(rev - (r["balance"] - p["balance"]))
                self.stock_value[team].append(r["score"] - r["balance"])
            self._infer(ctx, t, ratings, lb)
        self.prev_lb = lb
        self.prev_ratings = ratings
        for sid in ctx.my_stores:
            self.prev_stock[sid] = ctx.my_stock(sid)

    def _infer(self, ctx, t, ratings, lb):
        pr = self.prev_ratings
        R = ctx.rules
        m = ctx.map
        # dead-store detection
        for s in m.stores:
            o = ctx.owner(s.id)
            if o is None or o == ctx.team_id:
                continue
            d = ratings[s.id] - pr[s.id]
            if abs(d + R.fulfillment_target * R.stockout_penalty_scale) < 1e-9 and pr[s.id] > R.min_rating + 0.05:
                self._zero_streak[s.id] += 1   # sold nothing despite willing demand
            elif d > -0.039:
                self._zero_streak[s.id] = 0
            if self._zero_streak[s.id] >= 3:
                self.dead.add(s.id)
            else:
                self.dead.discard(s.id)
        # zone averages from my single-zone stores
        self.zone_avg = {}
        for sid in ctx.my_stores:
            zones = m.stores[sid].zone_ids
            if len(zones) != 1 or sid not in self.prev_stock:
                continue
            p = ctx.my_price(sid)  # observe() runs before we re-price: this is the price used in tick t
            deliv = self._my_deliveries(ctx, sid, t)
            before = min(m.stores[sid].shelf_capacity, self.prev_stock.get(sid, 0) + deliv)
            sold = max(0, before - ctx.my_stock(sid))
            willing, _ = self._willing_at(ctx, sid, p, pr)
            f = self._fill_adj(ctx, sold, willing)
            d = ratings[sid] - pr[sid]
            if ratings[sid] in (R.max_rating, R.min_rating) or sold == 0:
                continue
            x = d - f
            if abs(x) < 1e-9:
                continue  # alone in zone, or priced exactly at the average
            self.zone_avg[zones[0]] = p / (1 - x / R.rating_delta_scale)
        # rival prices
        est = {}
        for team in ctx.team_ids:
            if team == ctx.team_id:
                continue
            stores = ctx.stores_of(team)
            obs = [s for s in stores if len(m.stores[s].zone_ids) == 1 and m.stores[s].zone_ids[0] in self.zone_avg
                   and s not in self.dead and pr[s] < R.max_rating and ratings[s] > R.min_rating]
            if not obs:
                continue
            rev = self.revenue[team][-1] if self.revenue[team] else 0
            fgrid = [i / 1000 for i in range(-40, 5)]

            def cand(s, f):
                avg = self.zone_avg[m.stores[s].zone_ids[0]]
                d = ratings[s] - pr[s]
                p = avg * (1 - (d - f) / R.rating_delta_scale)
                if p <= 0:
                    return None
                fill = R.fulfillment_target + (f / R.fulfillment_reward_scale if f >= 0 else f / R.stockout_penalty_scale)
                w, _ = self._willing_at(ctx, s, p, pr)
                return p, p * max(0.0, min(1.0, fill)) * w

            others_unobs = [s for s in stores if s not in obs and s not in self.dead]
            if len(obs) == 1 and not others_unobs:
                best = None
                for f in fgrid:
                    c = cand(obs[0], f)
                    if c and (best is None or abs(c[1] - rev) < best[0]):
                        best = (abs(c[1] - rev), c[0])
                if best:
                    est[obs[0]] = best[1]
            elif len(obs) == 2 and not others_unobs:
                cs = [[cand(obs[0], f) for f in fgrid], [cand(obs[1], f) for f in fgrid]]
                best = None
                for a in cs[0]:
                    if not a:
                        continue
                    for b in cs[1]:
                        if b and (best is None or abs(a[1] + b[1] - rev) < best[0]):
                            best = (abs(a[1] + b[1] - rev), a[0], b[0])
                if best:
                    est[obs[0]], est[obs[1]] = best[1], best[2]
            else:
                for s in obs:
                    c = cand(s, R.fulfillment_reward_scale * (1 - R.fulfillment_target))
                    if c:
                        est[s] = c[0]
        # method 2: rival store that is the only seller in all its zones ->
        # rating delta = pure fulfillment (fill known) -> invert revenue.
        for team in ctx.team_ids:
            if team == ctx.team_id:
                continue
            stores = [s for s in ctx.stores_of(team) if s not in self.dead]
            todo = [s for s in stores if s not in est]
            if len(todo) != 1:
                continue
            s = todo[0]
            alone = True
            for zid in m.stores[s].zone_ids:
                for o in m.zones[zid].store_ids:
                    if o != s and ctx.owner(o) is not None and o not in self.dead:
                        alone = False
            if not alone or ratings[s] in (R.max_rating, R.min_rating):
                continue
            f = ratings[s] - pr[s]
            fill = R.fulfillment_target + (f / R.fulfillment_reward_scale if f >= 0 else f / R.stockout_penalty_scale)
            rev = (self.revenue[team][-1] if self.revenue[team] else 0) - sum(est.get(o, 0) * 0 for o in stores)
            other = [o for o in stores if o != s]
            if other and not all(o in est for o in other):
                continue
            # subtract the other store's revenue estimate (fully served assumption)
            for o in other:
                w, _ = self._willing_at(ctx, o, est[o], pr)
                rev -= est[o] * w
            if rev <= 0 or fill <= 0:
                continue
            prior = self.price_est.get(s, 0.6 * ctx.reservation_price)
            best = None
            p = 1.0
            while p < ctx.reservation_price:
                w, _ = self._willing_at(ctx, s, p, pr)
                err = abs(p * fill * w - rev)
                key = (round(err / max(1.0, rev) * 50), abs(p - prior))  # ~2% tolerance, then closest to prior
                if best is None or key < best[0]:
                    best = (key, p)
                p += 0.5
            if best:
                est[s] = best[1]
        self.price_est.update(est)
        self.history.append({"tick": t, "est": est, "zone_avg": dict(self.zone_avg), "dead": set(self.dead)})

    # ---------------------------------------------------------- summaries
    def team_summary(self, team: int, window: int = 5) -> dict:
        rv = self.revenue[team][-window:]
        sp = self.spend[team][-window:]
        return dict(rev_per_tick=sum(rv) / max(1, len(rv)), spend_per_tick=sum(sp) / max(1, len(sp)),
                    stock_value=self.stock_value[team][-1] if self.stock_value[team] else 0)
