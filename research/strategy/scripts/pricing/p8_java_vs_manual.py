"""Q8: checks of the Java formulas against the manual.

(a) Reproduce the manual's worked example (zone 200, two stores, R=60) with the engine.
(b) Java Math.round (half-up) vs Python round (banker's): how often a bot that uses
    Python round() mis-forecasts maxDemand / willing demand.
(c) Price term bounds: +RATING_DELTA_SCALE at most, unbounded below.
(d) '>=2 stores sell' counts the SAME team's two stores; a sale of 1 unit gets full weight.
"""
import math
import market as M
from bot.training.simulator.map_loader import GameMap, Zone, Store, Supplier
from bot.training.simulator.engine import Engine, PLAYING
from bot.training.simulator.rules import java_round


def part_a():
    stores = [Store(0, "A", 1000, [0]), Store(1, "B", 1000, [0])]
    zones = [Zone(0, "Z", 200, [0, 1])]
    g = GameMap(zones, stores, [Supplier(0, "s", 20, 1000)])
    e = Engine(g, [0, 1], playing_ticks=5)
    e.phase = PLAYING
    for s, t in ((0, 0), (1, 1)):
        e.store_owner[s] = t
        e.teams[t].owned_stores.add(s)
    e.store_price[:] = [20, 40]
    e.store_stock[:] = [80, 50]
    e.step_tick()
    print("=== Q8a: manual worked example -> ratings", [round(r, 6) for r in e.store_rating],
          "(manual: 3.013889, 2.981778)")


def part_b():
    print("\n=== Q8b: Java half-up vs Python round() mismatches ===")
    mism = sum(1 for c in range(0, 1001) if java_round(c * 1.5) != round(c * 1.5))
    print(f"maxDemand=round(customers*1.5): {mism}/1001 customer counts differ (every odd customers ≡ 3 mod 4,"
          f" e.g. 147*1.5=220.5 -> Java 221, Python {round(220.5)})")
    R = M.R_DEFAULT
    tot = bad = 0
    for md in range(1, 700):
        for p in range(1, 66):
            x = md * max(0.0, 1 - p / R)
            tot += 1
            bad += java_round(x) != round(x)
    print(f"willing=round(maxDemand*(1-p/R)): {bad}/{tot} (maxDemand,price) pairs differ (R non-integer -> rare)")
    mism_c = 0
    for pop in range(200, 460, 10):
        for r1 in [x / 100 for x in range(50, 501, 7)]:
            for r2 in (3.0, 2.5, 4.1):
                x = pop * r1 / (r1 + r2)
                mism_c += java_round(x) != round(x)
    print(f"customers=round(pop*r/sum): {mism_c} mismatches in a 26x65x3 sweep (only exact .5 cases)")


def part_c():
    print("\n=== Q8c: price term per tick for one store vs zone average 38 (scale 0.05) ===")
    for p in (1, 10, 20, 30, 38, 45, 55, 65):
        print(f"price {p:>2}: {0.05 * (38 - p) / 38:+.4f}")
    print("zone avg dragged to 5 by a dumper, store @42:", f"{0.05 * (5 - 42) / 5:+.3f}/tick")


def part_d():
    print("\n=== Q8d: own two stores make the zone 'contested'; a 1-unit sale gets full weight ===")
    g = M.mini_map([400], [[0, 1]], [400, 400])
    m = M.Market(g, {0: 0, 1: 0}, 1)
    m.step({0: 40, 1: 60}, {0: (200, 18), 1: (1, 18)})
    s = m.hist[0]["stores"]
    print(f"same team: store0 sold {s[0]['sold']}@40 -> {s[0]['rating_after']:.4f}; store1 sold {s[1]['sold']}@60 -> "
          f"{s[1]['rating_after']:.4f} (one unit sold, full price penalty + stockout)")


if __name__ == "__main__":
    part_a(); part_b(); part_c(); part_d()
