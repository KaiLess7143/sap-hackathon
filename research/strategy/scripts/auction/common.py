"""Shared helpers for the auction / store-valuation research scripts.

Run any script in this folder with:
  source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
  PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python <script>.py

Everything economic goes through the validated simulator in
sim-ref/bot/training/simulator (read-only). This module only adds:
  * closed-form profit formulas (analytic model),
  * an "operator" controller that runs owned stores sensibly inside the
    simulator (price near the monopoly optimum, rolling supplier contracts),
  * map helpers (zones per store, populations).
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field

SIM_REF = "/Users/vic/Documents/hackathon sap/sim-ref"
if SIM_REF not in sys.path:
    sys.path.insert(0, SIM_REF)

from bot.training.simulator.engine import Engine, PLAYING  # noqa: E402
from bot.training.simulator.map_loader import load_map  # noqa: E402
from bot.training.simulator.rules import GameRules  # noqa: E402

CONFIG_DIR = "/Users/vic/Documents/hackathon sap/SpiceRush/game-server/src/main/resources/config"
GAME_MAP = load_map(CONFIG_DIR)
RULES = GameRules()
R_PRICE = RULES.demand_elasticity_k * GAME_MAP.avg_wholesale_cost  # reservation price ~65.571
DPC = RULES.demand_per_customer
START_CASH = 100_000
MIN_SUPPLIER = min(s.price_per_unit for s in GAME_MAP.suppliers)


def max_duration(ticks: int, frac: float = 0.1) -> int:
    """GameService/ContractService cap: max(1, min(T, floor(T*frac)))."""
    return max(1, min(ticks, math.floor(ticks * frac)))


def c_eff(c: float, d: int) -> float:
    """Cost per *delivered* unit of a d-tick contract activated immediately:
    paid d ticks, delivers d-1 times (first delivery at startTick+1)."""
    if d <= 1:
        return math.inf
    return c * d / (d - 1)


def zone_pop(zid: int) -> int:
    return GAME_MAP.zones[zid].population


def store_zones(sid: int) -> list[int]:
    return GAME_MAP.stores[sid].zone_ids


def store_name(sid: int) -> str:
    return GAME_MAP.stores[sid].name


def opt_price(ce: float, R: float = R_PRICE) -> float:
    return (R + ce) / 2


def profit_per_capita_per_tick(ce: float, R: float = R_PRICE, dpc: float = DPC) -> float:
    """Max over p of (p-ce)*dpc*(1-p/R): dpc*(R-ce)^2/(4R)."""
    if ce >= R:
        return 0.0
    return dpc * (R - ce) ** 2 / (4 * R)


def analytic_store_profit(sid: int, n_rivals_by_zone: dict[int, int] | int, ticks: int,
                          c: float = 18.0, d: int | None = None, selling_ticks: int | None = None) -> float:
    """Closed-form profit of store sid over the game (equal ratings, all owners
    price at the optimum, shelf ignored -> checked separately)."""
    d = d or max_duration(ticks)
    ce = c_eff(c, d)
    if math.isinf(ce):
        return 0.0
    sell = selling_ticks if selling_ticks is not None else max(0, ticks - 1)  # first sale at tick 2
    pc = profit_per_capita_per_tick(ce)
    tot = 0.0
    for z in store_zones(sid):
        k = n_rivals_by_zone if isinstance(n_rivals_by_zone, int) else n_rivals_by_zone.get(z, 0)
        tot += zone_pop(z) / (1 + k) * pc
    return tot * sell


# ----------------------------------------------------------------- operator

@dataclass
class OperatorCfg:
    duration_cap: int = 10          # never sign longer than this (capital friendly)
    price: int | None = None        # fixed price override (None = optimise)
    qty_cap: int | None = None      # e.g. 10 units/contract for the naive reference bot
    contracts_per_supplier: bool = False  # naive bot: one contract per supplier, first 3 suppliers
    safety: float = 1.0             # order safety factor on forecast demand
    reserve_cash: int = 0           # do not spend below this
    min_supplier_index: int = 0     # restrict to suppliers sorted by price from this index


@dataclass
class Operator:
    """Runs all stores of one team inside an Engine. Deliberately simple but
    close to optimal for valuation: rolling contracts of length D, re-signed
    every D-1 ticks so deliveries are continuous, priced at argmax of
    (p - c_eff) * min(willing(p), shelf)."""
    team_id: int
    cfg: OperatorCfg = field(default_factory=OperatorCfg)
    next_sign: dict = field(default_factory=dict)
    min_cash: float = math.inf

    def forecast_customers(self, eng: Engine, sid: int) -> dict[int, int]:
        out = {}
        for z in store_zones(sid):
            zone = GAME_MAP.zones[z]
            elig = [s for s in zone.store_ids if eng.store_owner[s] != -1]
            tot = sum(eng.store_rating[s] for s in elig)
            out[z] = math.floor(zone.population * eng.store_rating[sid] / tot + 0.5) if tot > 0 else 0
        return out

    def willing(self, cust: dict[int, int], p: float) -> int:
        frac = max(0.0, 1 - p / R_PRICE) if p > 0 else 1.0
        return sum(math.floor(math.floor(c * DPC + 0.5) * frac + 0.5) for c in cust.values())

    def choose_price(self, eng: Engine, sid: int, ce: float) -> int:
        if self.cfg.price is not None:
            return self.cfg.price
        cust = self.forecast_customers(eng, sid)
        shelf = GAME_MAP.stores[sid].shelf_capacity
        best, bp = -1e18, 1
        for p in range(int(ce), int(R_PRICE) + 1):
            v = (p - ce) * min(self.willing(cust, p), shelf)
            if v > best:
                best, bp = v, p
        return bp

    def projected_used(self, eng: Engine, sup_id: int, at_tick: int) -> int:
        used = 0
        for t in eng.teams.values():
            for c in t.contracts.values():
                if c.supplier_id != sup_id:
                    continue
                if c.status == "ACTIVE" and c.end_tick >= at_tick:
                    used += c.quantity_per_tick
                elif c.status == "QUEUED" and c.end_tick > at_tick:
                    used += c.quantity_per_tick
        return used

    def act(self, eng: Engine):
        team = eng.teams[self.team_id]
        T = eng.playing_ticks
        maxd = eng.max_duration_ticks()
        d = min(maxd, self.cfg.duration_cap)
        for sid in sorted(team.owned_stores):
            sups = sorted(eng.map.suppliers, key=lambda s: (s.price_per_unit, s.id))[self.cfg.min_supplier_index:]
            ce = c_eff(sups[0].price_per_unit, d) if d >= 2 else 1e9
            price = self.choose_price(eng, sid, ce if d >= 2 else 40)
            if eng.store_price[sid] != price:
                eng.set_price(self.team_id, sid, price)
            if d < 2:
                continue
            nxt = self.next_sign.get(sid, 0)
            if eng.tick < nxt:
                continue
            if eng.tick + 2 > T:  # a contract signed now could never deliver before the end
                continue
            cust = self.forecast_customers(eng, sid)
            q = math.ceil(self.willing(cust, price) * self.cfg.safety)
            q = min(q, GAME_MAP.stores[sid].shelf_capacity)
            if self.cfg.qty_cap:
                q = min(q, self.cfg.qty_cap)
            if q <= 0:
                continue
            signed = False
            # cheapest supplier that fits the whole quantity (note: re-signing at
            # the same supplier needs 2q capacity for one tick, because the new
            # contract activates (step 3) before the old one expires (step 4)).
            frees = {s.id: s.capacity_per_tick - self.projected_used(eng, s.id, eng.tick + 1) for s in sups}
            full = [s for s in sups if frees[s.id] >= q]
            plan = []
            if full and full[0].price_per_unit <= sups[0].price_per_unit + 1:
                plan = [(full[0], q)]
            else:  # split across the cheapest suppliers
                left = q
                for s in sups:
                    take = min(left, frees[s.id])
                    if take > 0:
                        plan.append((s, take))
                        left -= take
                    if left <= 0:
                        break
            for s, qq in plan:
                afford = (team.balance - self.cfg.reserve_cash) // (s.price_per_unit * d)
                qq = min(qq, afford)
                if qq <= 0:
                    continue
                cid = eng.sign_contract(self.team_id, sid, s.id, int(qq), s.price_per_unit, d)
                if cid is not None:
                    signed = True
            if signed:
                self.next_sign[sid] = eng.tick + d - 1
            else:
                self.next_sign[sid] = eng.tick + 1  # retry next tick (capital/capacity)
        self.min_cash = min(self.min_cash, team.balance)


def run_playing(eng: Engine, operators: list[Operator]):
    """Move a freshly built engine straight into PLAYING (auction bypassed by
    direct ownership assignment) and run it to the end."""
    eng.phase = PLAYING
    eng.tick = 0
    for op in operators:
        op.act(eng)
    while eng.phase == PLAYING:
        eng.step_tick()
        if eng.phase != PLAYING:
            break
        for op in operators:
            op.act(eng)


def make_engine(team_ids: list[int], ticks: int, ownership: dict[int, int], cash: dict[int, int] | None = None,
                rules: GameRules | None = None) -> Engine:
    eng = Engine(GAME_MAP, team_ids, starting_balance=START_CASH, playing_ticks=ticks, rules=rules or RULES)
    for sid, tid in ownership.items():
        eng.store_owner[sid] = tid
        eng.teams[tid].owned_stores.add(sid)
    if cash:
        for tid, c in cash.items():
            eng.teams[tid].balance = c
    return eng
