"""Q1 + Q2: store value table on the default map.

Outputs (stdout, markdown):
  1. Analytic per-capita profit per tick and the shelf-binding check.
  2. Per-store value over the game for T=50 simulated in the validated engine
     (monopoly / shared with 1 rival per zone / shared with 2 rivals per zone),
     plus the analytic values for T in {16, 50, 100, 200, 500}.
  3. Expected value under random ownership (hypergeometric number of rival
     owners per zone) for N in {2, 4, 8, 16} teams x 2 stores.
  4. Rival-quality scenarios for one store (naive reference bot / undercutter /
     dead store) - shows that a bad rival still steals customers.

Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python store_values.py
"""
from __future__ import annotations

import math
from functools import lru_cache

from common import (GAME_MAP, R_PRICE, START_CASH, Operator, OperatorCfg, analytic_store_profit, c_eff,
                    make_engine, max_duration, opt_price, profit_per_capita_per_tick, run_playing,
                    store_name, store_zones, zone_pop)

TICKS = [16, 50, 100, 200, 500]
DUR_CAP = 10  # capital-friendly contract length used for T >= 100


def rivals_for(sid: int, k: int) -> list[int]:
    """Pick k other stores in each zone of sid (prefer single-zone stores that
    do not also touch sid's other zones)."""
    picked = []
    for z in store_zones(sid):
        cands = [s for s in GAME_MAP.zones[z].store_ids if s != sid and s not in picked]
        cands.sort(key=lambda s: (len(store_zones(s)) > 1, s))
        picked += cands[:k]
    return picked


def simulate(sid: int, k: int, ticks: int, rival_cfg: OperatorCfg | None = None) -> dict:
    rivals = rivals_for(sid, k)
    team_ids = list(range(1 + len(rivals)))
    own = {sid: 0}
    for i, r in enumerate(rivals):
        own[r] = i + 1
    eng = make_engine(team_ids, ticks, own)
    ops = [Operator(0, OperatorCfg(duration_cap=DUR_CAP))]
    ops += [Operator(i + 1, rival_cfg or OperatorCfg(duration_cap=DUR_CAP)) for i in range(len(rivals))]
    run_playing(eng, ops)
    return {
        "profit": eng.net_worth(0) - START_CASH,
        "min_cash": ops[0].min_cash,
        "rating": eng.store_rating[sid],
        "rival_profit": [eng.net_worth(i + 1) - START_CASH for i in range(len(rivals))],
        "rival_rating": [eng.store_rating[r] for r in rivals],
        "n_rivals_by_zone": {z: sum(1 for r in rivals if z in store_zones(r)) for z in store_zones(sid)},
    }


@lru_cache(None)
def expected_share(sid: int, n_owned_total: int) -> float:
    """E[sum_z P_z/(1+K_z)] / sum_z P_z under uniformly random ownership of the
    other (n_owned_total-1) stores among the 23 others (approximation: zones
    treated independently)."""
    others = len(GAME_MAP.stores) - 1
    draws = min(others, n_owned_total - 1)
    num, den = 0.0, 0.0
    for z in store_zones(sid):
        m = len(GAME_MAP.zones[z].store_ids) - 1
        e = 0.0
        for kk in range(0, m + 1):
            p = math.comb(m, kk) * math.comb(others - m, draws - kk) / math.comb(others, draws) if draws - kk >= 0 and others - m >= draws - kk else 0.0
            e += p / (1 + kk)
        num += zone_pop(z) * e
        den += zone_pop(z)
    return num / den


def main():
    print("## 1. Analytic constants")
    print(f"reservation price R = {R_PRICE:.3f}")
    print("| T | max D | c_eff(18) | p* | profit/capita/tick (c=18) | c_eff(22) | profit/capita/tick (c=22) |")
    print("|---|---|---|---|---|---|---|")
    for T in TICKS:
        d = min(max_duration(T), DUR_CAP) if max_duration(T) >= 2 else max_duration(T)
        ce18, ce22 = c_eff(18, d), c_eff(22, d)
        print(f"| {T} | {max_duration(T)} (used {d}) | {ce18:.2f} | {opt_price(ce18) if d>1 else float('nan'):.1f} | "
              f"{profit_per_capita_per_tick(ce18) if d>1 else 0:.2f} | {ce22:.2f} | {profit_per_capita_per_tick(ce22) if d>1 else 0:.2f} |")

    print("\n## 1b. Shelf check (monopoly, T=50, c_eff=22.5): optimal willing demand vs shelf")
    ce = c_eff(18, 5)
    p = opt_price(ce)
    print(f"p*={p:.1f}")
    print("| store | zones | pop served | W(p*) monopoly | shelf | binding? | price at which shelf binds |")
    print("|---|---|---|---|---|---|---|")
    for s in GAME_MAP.stores:
        pop = sum(zone_pop(z) for z in s.zone_ids)
        w = 1.5 * pop * (1 - p / R_PRICE)
        pbind = R_PRICE * (1 - s.shelf_capacity / (1.5 * pop))
        print(f"| {s.name} | {'+'.join(GAME_MAP.zones[z].name for z in s.zone_ids)} | {pop} | {w:.0f} | {s.shelf_capacity} | "
              f"{'YES' if w > s.shelf_capacity else 'no'} | {pbind:.1f} |")

    print("\n## 2. Store value table (profit over the game, excluding auction price)")
    print("Sim = validated engine, T=50, all owners run the same near-optimal operator (equal ratings).")
    print("A(T) = analytic monopoly value for T ticks (c=18, D=min(maxD,10)). Shares: value scales with sum_z P_z/(1+k_z).")
    hdr = "| # | store | zones (pop) | shelf | Sim mono T50 | Sim +1 rival/zone T50 | Sim +2 rivals/zone T50 | min cash mono | A(16) | A(100) | A(200) | A(500) | E[share] N=2 | N=4 | N=8 | N=16 |"
    print(hdr)
    print("|---" * (hdr.count("|") - 1) + "|")
    rows = []
    for s in GAME_MAP.stores:
        sid = s.id
        r0 = simulate(sid, 0, 50)
        r1 = simulate(sid, 1, 50)
        r2 = simulate(sid, 2, 50)
        a = {T: analytic_store_profit(sid, 0, T, d=min(max_duration(T), DUR_CAP)) for T in TICKS}
        es = {N: expected_share(sid, min(24, 2 * N)) for N in (2, 4, 8, 16)}
        rows.append((r0["profit"], sid, s, r0, r1, r2, a, es))
    rows.sort(key=lambda x: -x[0])
    for i, (_, sid, s, r0, r1, r2, a, es) in enumerate(rows, 1):
        zs = " + ".join(f"{GAME_MAP.zones[z].name} ({zone_pop(z)})" for z in s.zone_ids)
        print(f"| {i} | {s.name} | {zs} | {s.shelf_capacity} | {r0['profit']:,} | {r1['profit']:,} | {r2['profit']:,} | "
              f"{r0['min_cash']:,} | {a[16]:,.0f} | {a[100]:,.0f} | {a[200]:,.0f} | {a[500]:,.0f} | "
              f"{es[2]:.2f} | {es[4]:.2f} | {es[8]:.2f} | {es[16]:.2f} |")

    print("\n## 4. Rival quality (Ginger Salt Shop, Sandsong 450, shared with 1 rival, T=50 and T=200)")
    sid = next(s.id for s in GAME_MAP.stores if s.name == "Ginger Salt Shop")
    scen = {
        "same optimal operator": OperatorCfg(duration_cap=DUR_CAP),
        "naive reference bot (price 27, 3x10 units)": OperatorCfg(price=27, qty_cap=10, duration_cap=20),
        "undercutter (price 30, full supply)": OperatorCfg(price=30, duration_cap=DUR_CAP),
        "dead store (owned, never stocks, price 0)": OperatorCfg(price=None, qty_cap=None, duration_cap=1),
    }
    print("| rival | T | our profit | our final rating | rival final rating | rival profit |")
    print("|---|---|---|---|---|---|")
    for name, cfg in scen.items():
        for T in (50, 200):
            if name.startswith("dead"):
                r = simulate_dead(sid, T)
            elif name.startswith("naive"):
                r = simulate_naive(sid, T)
            else:
                r = simulate(sid, 1, T, cfg)
            print(f"| {name} | {T} | {r['profit']:,} | {r['rating']:.2f} | {r['rival_rating'][0]:.2f} | {r['rival_profit'][0]:,} |")
    for T in (50, 200):
        r = simulate(sid, 0, T)
        print(f"| (monopoly reference) | {T} | {r['profit']:,} | {r['rating']:.2f} | - | - |")


class DeadOperator(Operator):
    def act(self, eng):
        pass


def simulate_dead(sid, T):
    rivals = rivals_for(sid, 1)
    own = {sid: 0, rivals[0]: 1}
    eng = make_engine([0, 1], T, own)
    ops = [Operator(0, OperatorCfg(duration_cap=DUR_CAP)), DeadOperator(1)]
    run_playing(eng, ops)
    return {"profit": eng.net_worth(0) - START_CASH, "rating": eng.store_rating[sid],
            "rival_rating": [eng.store_rating[rivals[0]]], "rival_profit": [eng.net_worth(1) - START_CASH]}


class NaiveOperator(Operator):
    """Port of the reference playbot: one 10-unit contract with each of the
    first 3 suppliers (map order), duration min(20, maxD), price = first
    contracted supplier price x 1.2; re-signs when a supplier's contract ends."""
    def act(self, eng):
        team = eng.teams[self.team_id]
        if not team.owned_stores:
            return
        sid = sorted(team.owned_stores)[0]
        d = min(20, eng.max_duration_ticks())
        live = [c for c in team.contracts.values() if c.status in ("ACTIVE", "QUEUED")]
        covered = {c.supplier_id for c in live}
        n = len(live)
        for s in eng.map.suppliers:
            if n >= 3:
                break
            if s.id in covered:
                continue
            if eng.sign_contract(self.team_id, sid, s.id, 10, s.price_per_unit, d) is not None:
                n += 1
                if eng.store_price[sid] == 0:
                    eng.set_price(self.team_id, sid, int(s.price_per_unit * 1.2))


def simulate_naive(sid, T):
    rivals = rivals_for(sid, 1)
    own = {sid: 0, rivals[0]: 1}
    eng = make_engine([0, 1], T, own)
    ops = [Operator(0, OperatorCfg(duration_cap=DUR_CAP)), NaiveOperator(1)]
    run_playing(eng, ops)
    return {"profit": eng.net_worth(0) - START_CASH, "rating": eng.store_rating[sid],
            "rival_rating": [eng.store_rating[rivals[0]]], "rival_profit": [eng.net_worth(1) - START_CASH]}


if __name__ == "__main__":
    main()
