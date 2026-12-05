"""Shared helpers for the pricing/rating research scripts.

Wraps the validated Python port of the Java server (sim-ref/bot/training/simulator,
read-only) so every number below is produced by the same shopping/rating code path
as SimulationEngine.java (simulateShopping / updateRatings).

Supply is idealised: instead of modelling contracts (another agent's domain) we
inject a per-tick delivery before shopping (step 2 of the tick), capped by shelf
space, and charge `unit_cost` per delivered unit. Net worth = cash + 18 * stock.

Run any script with:
  source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
  PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:$(dirname $0)" python <script>.py
"""
from __future__ import annotations

import math
from dataclasses import replace
from typing import Callable

from bot.training.simulator.map_loader import load_map, GameMap, Zone, Store, Supplier
from bot.training.simulator.engine import Engine, PLAYING
from bot.training.simulator.rules import GameRules, java_round

DEFAULT_MAP = load_map()
DEFAULT_SUPPLIERS = DEFAULT_MAP.suppliers
AVG_WHOLESALE = DEFAULT_MAP.avg_wholesale_cost          # 153/7 = 21.857
MIN_SUPPLIER_PRICE = min(s.price_per_unit for s in DEFAULT_SUPPLIERS)  # 18
R_DEFAULT = 3.0 * AVG_WHOLESALE                          # 65.571


def reservation(rules: GameRules = GameRules()) -> float:
    return rules.demand_elasticity_k * AVG_WHOLESALE


def willing(max_demand: int, price: float, R: float) -> int:
    frac = max(0.0, 1 - price / R) if price > 0 else 1.0
    return java_round(max_demand * frac)


def mini_map(zone_pops: list[int], zone_stores: list[list[int]], shelves: list[int]) -> GameMap:
    """Build a synthetic map; suppliers are the default ones (so R = 65.571)."""
    stores = [Store(id=i, name=f"S{i}", shelf_capacity=c) for i, c in enumerate(shelves)]
    zones = []
    for zi, (pop, sids) in enumerate(zip(zone_pops, zone_stores)):
        zones.append(Zone(id=zi, name=f"Z{zi}", population=pop, store_ids=list(sids)))
        for sid in sids:
            stores[sid].zone_ids.append(zi)
    sups = [Supplier(id=s.id, name=s.name, price_per_unit=s.price_per_unit,
                     capacity_per_tick=s.capacity_per_tick) for s in DEFAULT_SUPPLIERS]
    return GameMap(zones=zones, stores=stores, suppliers=sups)


class Market:
    """Thin driver around the validated Engine.step_tick()."""

    def __init__(self, gmap: GameMap, owners: dict[int, int], ticks: int,
                 rules: GameRules | None = None, init_ratings: dict[int, float] | None = None):
        self.rules = rules or GameRules()
        teams = sorted(set(owners.values()))
        self.eng = Engine(gmap, team_ids=teams, playing_ticks=ticks, rules=self.rules)
        self.eng.phase = PLAYING
        for sid, t in owners.items():
            self.eng.store_owner[sid] = t
            self.eng.teams[t].owned_stores.add(sid)
        if init_ratings:
            for sid, r in init_ratings.items():
                self.eng.store_rating[sid] = r
        self.map = gmap
        self.owners = owners
        self.R = self.eng._reservation_price
        self.cost = {t: 0 for t in teams}          # cash spent on goods
        self.revenue = {t: 0 for t in teams}
        self.hist: list[dict] = []

    # ---- deterministic demand forecast (what a bot can compute from public zone-stats)
    def forecast_willing(self, sid: int, price: float) -> int:
        e = self.eng
        tot = 0
        for zid in self.map.stores[sid].zone_ids:
            zone = self.map.zones[zid]
            elig = [s for s in zone.store_ids if e.store_owner[s] != -1]
            tr = sum(e.store_rating[s] for s in elig)
            cust = java_round(zone.population * e.store_rating[sid] / tr)
            md = java_round(cust * self.rules.demand_per_customer)
            tot += willing(md, price, self.R)
        return tot

    def max_demand(self, sid: int) -> int:
        return self.forecast_willing(sid, 0)

    def step(self, prices: dict[int, int], deliveries: dict[int, tuple[int, float]]):
        e = self.eng
        for sid, p in prices.items():
            e.store_price[sid] = p                 # 0 == "never priced" (sells free)
        for sid, (q, c) in deliveries.items():
            free = self.map.stores[sid].shelf_capacity - e.store_stock[sid]
            d = max(0, min(q, free))
            e.store_stock[sid] += d
            self.cost[self.owners[sid]] += d * c
        pre_stock = list(e.store_stock)
        pre_rating = list(e.store_rating)
        will = {sid: self.forecast_willing(sid, e.store_price[sid]) for sid in self.owners}
        e.step_tick()
        rec = {"tick": e.tick, "stores": {}}
        for sid in self.owners:
            sold = pre_stock[sid] - e.store_stock[sid]
            rev = sold * e.store_price[sid]
            self.revenue[self.owners[sid]] += rev
            rec["stores"][sid] = dict(price=e.store_price[sid], sold=sold, willing=will[sid],
                                      stock_before=pre_stock[sid], rating_before=pre_rating[sid],
                                      rating_after=e.store_rating[sid], revenue=rev)
        self.hist.append(rec)
        return rec

    def net_worth_delta(self, team: int) -> float:
        """Profit vs. start: revenue - goods cost + leftover stock valued at 18."""
        inv = sum(self.eng.store_stock[s] for s, t in self.owners.items() if t == team)
        return self.revenue[team] - self.cost[team] + inv * MIN_SUPPLIER_PRICE


# ------------------------------------------------------------------ policies
PricePolicy = Callable[[Market, int, int], int]       # (market, store, tick) -> price


def const(p: int) -> PricePolicy:
    return lambda m, sid, t: p


def run(gmap: GameMap, owners: dict[int, int], ticks: int, price_pol: dict[int, PricePolicy],
        supply: dict[int, tuple[str, float]], rules: GameRules | None = None,
        init_ratings=None, first_delivery_tick: dict[int, int] | None = None,
        stop_supply_before_end: dict[int, int] | None = None) -> Market:
    """supply[sid] = (mode, unit_cost). mode: 'oracle' (deliver exactly the forecast
    willing demand at the chosen price, capped by shelf), 'shelf' (top up to shelf),
    'none', or an int-string 'q:<n>' fixed flow of n per tick."""
    m = Market(gmap, owners, ticks, rules, init_ratings)
    fdt = first_delivery_tick or {}
    stop = stop_supply_before_end or {}
    for t in range(1, ticks + 1):
        prices = {sid: pol(m, sid, t) for sid, pol in price_pol.items()}
        for sid, p in prices.items():
            m.eng.store_price[sid] = p
        deliv = {}
        for sid, (mode, c) in supply.items():
            if t < fdt.get(sid, 1) or t > ticks - stop.get(sid, 0):
                continue
            stock = m.eng.store_stock[sid]
            if mode == "oracle":
                need = m.forecast_willing(sid, prices.get(sid, 0)) - stock
            elif mode == "shelf":
                need = m.map.stores[sid].shelf_capacity - stock
            elif mode.startswith("q:"):
                need = int(mode[2:])
            else:
                need = 0
            if need > 0:
                deliv[sid] = (need, c)
        m.step(prices, deliv)
    return m


def static_opt_price(max_demand: int, stock: int, unit_cost: float, R: float = R_DEFAULT) -> tuple[int, float]:
    """argmax_p (p - c) * min(stock, willing(p)) over integer prices; leftover valued at c."""
    best = (1, -1e18)
    for p in range(1, int(math.ceil(R)) + 1):
        s = min(stock, willing(max_demand, p, R))
        v = (p - unit_cost) * s
        if v > best[1]:
            best = (p, v)
    return best
