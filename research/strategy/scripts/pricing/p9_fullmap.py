"""Integration check on the DEFAULT map: our pricing policy vs simple ones, many random
ownership draws. Every owned store gets oracle supply from tick 2 (first possible delivery),
unit cost 18 (and 21.86). Rival teams pick one constant price from {27, 33, 38, 42}.

Our policies:
  hint33   : const 33 (manual "about half the reservation price")
  static42 : const 42 ((R+c)/2)
  smart2   : like smart but cost-aware p_static=round((R+c)/2) and contested undercut
             delta = min(12, round(ticks_left/18))  (auto-ramps to p_static at the end)
  smart    : tick-1 shield (price 66, empty shelf), monopoly stores (no other owned store in
             any of their zones) -> 42, contested -> 40 with a linear ramp to 42 over the last 20%.
"""
import math
import random
import statistics
import sys
import market as M

R = M.R_DEFAULT


def contested(gmap, owners, sid):
    for zid in gmap.stores[sid].zone_ids:
        if any(s != sid and s in owners for s in gmap.zones[zid].store_ids):
            return True
    return False


def smart(gmap, owners, T):
    def pol(m, sid, t):
        if t == 1:
            return math.ceil(R)
        if not contested(gmap, owners, sid):
            return 42
        start = int(0.8 * T)
        if t <= start:
            return 40
        return round(40 + 2 * (t - start) / max(1, T - start))
    return pol


def smart2(gmap, owners, T, c, div=18.0, cap=12):
    """cost-aware: p_static=round((R+c)/2); contested -> p_static - min(cap, L/div), L = ticks left."""
    p_static = round((R + c) / 2)
    def pol(m, sid, t):
        if t == 1:
            return math.ceil(R)
        if not contested(gmap, owners, sid):
            return p_static
        L = T - t
        return p_static - min(cap, round(L / div))
    return pol


def one_game(seed, n_teams, T, our_kind, c):
    rng = random.Random(seed)
    gmap = M.DEFAULT_MAP
    stores = list(range(len(gmap.stores)))
    rng.shuffle(stores)
    owners = {}
    for t in range(n_teams):
        for sid in stores[2 * t: 2 * t + 2]:
            owners[sid] = t
    rival_price = {t: rng.choice([27, 33, 38, 42]) for t in range(1, n_teams)}
    pols, sup = {}, {}
    for sid, t in owners.items():
        if t == 0:
            pols[sid] = {"hint33": M.const(33), "static42": M.const(42), "smart": smart(gmap, owners, T),
                            "smart2": smart2(gmap, owners, T, c)}[our_kind]
        else:
            pols[sid] = M.const(rival_price[t])
        sup[sid] = ("oracle", c)
    m = M.run(gmap, owners, T, pols, sup, first_delivery_tick={s: 2 for s in owners})
    return m.net_worth_delta(0)


def main():
    seeds = range(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
    for c in (18.0, 21.857):
        for n_teams in (4, 8, 12):
            for T in (16, 50, 200):
                res = {}
                for kind in ("hint33", "static42", "smart", "smart2"):
                    res[kind] = statistics.mean(one_game(s, n_teams, T, kind, c) for s in seeds)
                print(f"c={c:.2f} teams={n_teams:>2} T={T:>3}: mean our NW-delta  hint33={res['hint33']:>10,.0f}"
                      f"  static42={res['static42']:>10,.0f} ({100 * (res['static42'] / res['hint33'] - 1):+.1f}%)"
                      f"  smart={res['smart']:>10,.0f} ({100 * (res['smart'] / res['hint33'] - 1):+.1f}% vs hint,"
                      f" {100 * (res['smart'] / res['static42'] - 1):+.2f}% vs static)"
                      f"  smart2={res['smart2']:>10,.0f} ({100 * (res['smart2'] / res['static42'] - 1):+.2f}% vs static)")


if __name__ == "__main__":
    main()
