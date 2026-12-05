"""S3 - is supply scarce? per-store demand vs shelf; optimal quantityPerTick
(hypotheses 3, 4).

Uses the real default map and the exact demand formula (SimulationEngine.java
:390-436): customers = round(pop * r / sum r); pool = round(1.5 * customers);
willing = round(pool * max(0, 1 - price / (3 * avgListPrice))).
All ratings = 3.0 (start of game) unless stated.
"""
from __future__ import annotations

import random

from common import load_map
from bot.training.simulator.rules import java_round


def willing_by_store(gm, owned: set[int], price_of, rating=None):
    R = 3 * gm.avg_wholesale_cost
    rating = rating or {s.id: 3.0 for s in gm.stores}
    out = {sid: 0 for sid in owned}
    pools = {sid: 0 for sid in owned}
    for z in gm.zones:
        el = [s for s in z.store_ids if s in owned]
        tot = sum(rating[s] for s in el)
        for s in el:
            cust = java_round(z.population * rating[s] / tot)
            pool = java_round(cust * 1.5)
            frac = max(0.0, 1 - price_of(s) / R)
            out[s] += java_round(pool * frac)
            pools[s] += pool
    return out, pools


def main():
    gm = load_map()
    R = 3 * gm.avg_wholesale_cost
    print(f"avg list price {gm.avg_wholesale_cost:.4f} -> reservation price R = {R:.3f}; revenue-max price R/2 = {R/2:.2f}")

    sups = sorted(gm.suppliers, key=lambda s: s.price_per_unit)
    print("\n=== S3.a  Supplier ladder (cumulative capacity) ===")
    cum = 0
    for s in sups:
        cum += s.capacity_per_tick
        print(f"  {s.name:<30} price {s.price_per_unit:>2}  cap {s.capacity_per_tick:>4}  cumulative {cum:>5}")

    all_owned = set(range(len(gm.stores)))
    print("\n=== S3.b  Total willing demand per tick vs. price (all stores owned / 16 owned) ===")
    rng = random.Random(1)
    samples = [set(rng.sample(sorted(all_owned), 16)) for _ in range(300)]
    # "attractive 16": rank stores by their own pool when all owned (multi-zone stores first)
    w_all, pools_all = willing_by_store(gm, all_owned, lambda s: 0)
    top16 = set(sorted(all_owned, key=lambda s: -pools_all[s])[:16])
    print(f"{'price':>6} {'24 owned':>9} {'top-16 owned':>12} {'random-16 avg':>13} | marginal supplier (24 owned)")
    for p in (0, 20, 25, 28, 30, 33, 36, 40, 45, 50):
        a = sum(willing_by_store(gm, all_owned, lambda s: p)[0].values())
        b = sum(willing_by_store(gm, top16, lambda s: p)[0].values())
        c = sum(sum(willing_by_store(gm, smp, lambda s: p)[0].values()) for smp in samples) / len(samples)
        cum, marg = 0, None
        for s in sups:
            cum += s.capacity_per_tick
            if cum >= a:
                marg = f"{s.name.split()[0]} ({s.price_per_unit})"
                break
        print(f"{p:>6} {a:>9} {b:>12} {c:>13.0f} | {marg}")
    print("Note: 8 unowned stores' zones still have demand only through owned stores; with 16 owned the"
          " whole zone population is split among fewer stores (unowned get 0 customers).")

    print("\n=== S3.c  Per-store pool (price 0) and willing demand at 33 vs shelf (all ratings 3.0) ===")
    print(f"{'store':<28} {'shelf':>5} {'zones':>5} | {'pool24':>6} {'will@33 (24own)':>15} | "
          f"{'will@33 top16':>13} | {'shelf/will (top16)':>18}")
    w24, _ = willing_by_store(gm, all_owned, lambda s: 33)
    w16, _ = willing_by_store(gm, top16, lambda s: 33)
    for s in sorted(gm.stores, key=lambda s: -pools_all[s.id]):
        t16 = w16.get(s.id)
        ratio = f"{s.shelf_capacity / t16:5.1f}" if t16 else "  -"
        print(f"{s.name:<28} {s.shelf_capacity:>5} {len(s.zone_ids):>5} | {pools_all[s.id]:>6} {w24[s.id]:>15} | "
              f"{str(t16 if t16 is not None else '-'):>13} | {ratio:>18}")
    print(f"max willing@33 for any store (top16): {max(w16.values())}, min shelf {min(s.shelf_capacity for s in gm.stores)}"
          " -> shelf never binds for one tick of sales; it only matters as a buffer.")

    print("\n=== S3.d  Rating upside: willing@33 of the best store if its rating rises (others 3.0, top16) ===")
    best = max(top16, key=lambda s: w16[s])
    for r in (3.0, 3.2, 3.5, 4.0, 5.0):
        rt = {s.id: 3.0 for s in gm.stores}
        rt[best] = r
        w, _ = willing_by_store(gm, top16, lambda s: 33, rt)
        print(f"  {gm.stores[best].name} rating {r}: willing {w[best]}/tick  (shelf {gm.stores[best].shelf_capacity})")

    print("\n=== S3.e  Cheap-supplier contention ===")
    tot16 = sum(w16.values())
    print(f"  demand@33 with 16 owned stores ~{tot16}/tick; Sandfire(18) 593 + Mirage(19) 621 = 1214 cover "
          f"{100*1214/tot16:.0f}% -> the 2 cheapest suppliers are contested, the rest of the ladder is not.")
    print(f"  Per-team demand ~{tot16/8:.0f}/tick -> Sandfire alone can serve ~{593/(tot16/8):.1f} teams.")


if __name__ == "__main__":
    main()
