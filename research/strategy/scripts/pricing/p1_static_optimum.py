"""Q1: static (one-tick) optimal price with stock cap and unit cost.

profit(p) = (p - c) * min(S, willing(p)),  willing = round(M * (1 - p/R)), Java rounding.
Closed form without cap: p* = (R + c)/2, units* = M (R - c) / (2R).
Shelf binds iff M (R - c)/(2R) > S  ->  then p = R (1 - S/M) (stock-clearing).
"""
import math
from market import DEFAULT_MAP, R_DEFAULT, AVG_WHOLESALE, static_opt_price, willing
from bot.training.simulator.rules import java_round

COSTS = [0, 18, AVG_WHOLESALE, 24]


def zone_table():
    print("=== Q1a: per zone, n equal-rated owned stores, per-tick optimum (stock = that store's shelf) ===")
    print(f"R = {R_DEFAULT:.3f}; closed-form p* = (R+c)/2: " +
          ", ".join(f"c={c:.2f}->{(R_DEFAULT + c) / 2:.2f}" for c in COSTS))
    hdr = f"{'zone':<18}{'pop':>4}{'n':>3}{'cust':>5}{'M':>5}{'shelf':>6} | " + \
          " | ".join(f"c={c:>5.2f}: p  units  profit" for c in COSTS) + " | binds@c=18"
    print(hdr)
    for z in DEFAULT_MAP.zones:
        shelves = [DEFAULT_MAP.stores[s].shelf_capacity for s in z.store_ids]
        for n in range(1, len(z.store_ids) + 1):
            cust = java_round(z.population / n)
            M = java_round(cust * 1.5)
            S = min(shelves)
            row = f"{z.name:<18}{z.population:>4}{n:>3}{cust:>5}{M:>5}{S:>6} | "
            parts = []
            for c in COSTS:
                p, v = static_opt_price(M, S, c)
                parts.append(f"        {p:>3} {min(S, willing(M, p, R_DEFAULT)):>5} {v:>8.0f}")
            p18, _ = static_opt_price(M, 10 ** 9, 18)
            binds = willing(M, p18, R_DEFAULT) > S
            print(row + " | ".join(parts) + f" | {binds}")


def multizone():
    print("\n=== Q1b: multi-zone stores as monopolist of BOTH zones (worst case for shelf) ===")
    for s in DEFAULT_MAP.stores:
        if len(s.zone_ids) < 2:
            continue
        pops = [DEFAULT_MAP.zones[z].population for z in s.zone_ids]
        M = sum(java_round(p * 1.5) for p in pops)
        p_unc, _ = static_opt_price(M, 10 ** 9, 18)
        p_cap, v_cap = static_opt_price(M, s.shelf_capacity, 18)
        print(f"{s.name:<26} pops={pops} M={M} shelf={s.shelf_capacity} "
              f"unconstrained p={p_unc} units={willing(M, p_unc, R_DEFAULT)}  with shelf p={p_cap} "
              f"units={min(s.shelf_capacity, willing(M, p_cap, R_DEFAULT))} profit/tick={v_cap:.0f}")


def parametric():
    print("\n=== Q1c: parametric — when does the shelf bind at the profit optimum? (c=18) ===")
    print("threshold: customers_served > shelf * 2R / (dpc * (R - c))")
    for k in (2, 3, 4, 5):
        R = k * AVG_WHOLESALE
        for dpc in (1.0, 1.5, 2.0, 3.0):
            thr = 2 * R / (dpc * (R - 18))
            # fraction of default (zone, store) monopoly pairs where shelf binds
            binds = tot = 0
            for z in DEFAULT_MAP.zones:
                for sid in z.store_ids:
                    S = DEFAULT_MAP.stores[sid].shelf_capacity
                    tot += 1
                    if z.population > S * thr:
                        binds += 1
            pstar = (R + 18) / 2
            print(f"k={k} dpc={dpc}: R={R:6.2f} p*={pstar:6.2f} binds if cust > {thr:.3f} x shelf;"
                  f" monopoly binds in {binds}/{tot} zone-store pairs")


def revenue_curve():
    print("\n=== Q1d: profit curve for a monopolist in Sandsong Ridge (M=675, shelf 440), c=18 vs 24 ===")
    M = 675
    for p in (27, 30, 33, 36, 39, 40, 41, 42, 43, 44, 45, 48, 51, 55, 60):
        u = min(440, willing(M, p, R_DEFAULT))
        print(f"p={p:>2} units={u:>3} revenue={p * u:>6} profit@18={(p - 18) * u:>6} profit@24={(p - 24) * u:>6}")


if __name__ == "__main__":
    zone_table()
    multizone()
    parametric()
    revenue_curve()
