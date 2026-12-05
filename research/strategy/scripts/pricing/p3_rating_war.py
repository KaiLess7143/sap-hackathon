"""Q3: rating war in a contested zone — when does undercutting pay?

Zone pop 400 (Sandgrouse-like), shelves 400, oracle supply for every active store
(full fulfillment -> +0.004/tick each), unit cost c. We search our best price policy
against fixed rival behaviours, for several game lengths.

Policy families:
  const(p)                      one price all game
  two-phase(p1, K, p2)          p1 for ticks 1..K, p2 afterwards
  three-phase(p1,K,p2,E,p3)     + endgame price p3 for the last E ticks
Also: symmetric equilibrium of the const-price game (iterated best response).
"""
import itertools
import sys
import market as M

POP = 400
T_LIST = [16, 50, 100, 200, 500]


def duel(T, our_pol, rival_pols, c=18.0, rival_supply=None, pop=POP, init=None):
    n = 1 + len(rival_pols)
    g = M.mini_map([pop], [list(range(n))], [400] * n)
    owners = {i: i for i in range(n)}
    pol = {0: our_pol}
    sup = {0: ("oracle", c)}
    for i, rp in enumerate(rival_pols, start=1):
        pol[i] = rp
        sup[i] = (rival_supply or {}).get(i, ("oracle", c))
    m = M.run(g, owners, T, pol, sup, init_ratings=init)
    return m


def two_phase(p1, K, p2):
    return lambda m, sid, t: p1 if t <= K else p2


def three_phase(p1, K, p2, E, p3, T):
    return lambda m, sid, t: p3 if t > T - E else (p1 if t <= K else p2)


def best_const(T, rivals, c=18.0, prices=range(20, 56), **kw):
    res = [(p, duel(T, M.const(p), rivals, c, **kw).net_worth_delta(0)) for p in prices]
    return max(res, key=lambda x: x[1]), dict(res)


def best_two_phase(T, rivals, c=18.0, **kw):
    best = None
    for p1 in range(20, 46, 2):
        for frac in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
            K = max(1, round(frac * T))
            for p2 in range(38, 50, 1):
                v = duel(T, two_phase(p1, K, p2), rivals, c, **kw).net_worth_delta(0)
                if best is None or v > best[1]:
                    best = ((p1, K, p2), v)
    return best


RIVALS = {
    "rival@27 (naive margin 1.2)": [M.const(27)],
    "rival@33 (R/2 manual hint)": [M.const(33)],
    "rival@38 (LLM-ish)": [M.const(38)],
    "rival@42 (static optimum)": [M.const(42)],
    "3 rivals @33": [M.const(33)] * 3,
    "3 rivals @42": [M.const(42)] * 3,
}


def part_a():
    print("=== Q3a: best constant price vs fixed rivals (c=18), and gain vs naive static p=42 ===")
    for name, rv in RIVALS.items():
        line = f"{name:<30}"
        for T in T_LIST:
            (p, v), table = best_const(T, rv)
            gain = v / table[42] - 1
            line += f" | T={T}: p*={p} {gain * 100:+5.1f}%"
        print(line)


def part_b():
    print("\n=== Q3b: rating trajectories, us vs 1 rival @42, T=50 and T=200 (c=18) ===")
    for T in (50, 200):
        for p in (30, 36, 40, 42, 45):
            m = duel(T, M.const(p), [M.const(42)])
            r = m.eng.store_rating
            last = m.hist[-1]["stores"]
            print(f"T={T} us@{p}: ratings us={r[0]:.2f} rival={r[1]:.2f} share_last={last[0]['willing']} "
                  f"vs {last[1]['willing']} willing units;  our NW={m.net_worth_delta(0):,.0f} "
                  f"rival NW={m.net_worth_delta(1):,.0f}")


def part_c():
    print("\n=== Q3c: best two-phase policy (p1 for K ticks, then p2) vs best const, c=18 ===")
    for name in ("rival@33 (R/2 manual hint)", "rival@42 (static optimum)", "3 rivals @42"):
        rv = RIVALS[name]
        for T in (16, 50, 100, 200):
            (pc, vc), table = best_const(T, rv)
            (pol, v2) = best_two_phase(T, rv)
            print(f"{name:<28} T={T:>3}: const p={pc} NW={vc:>10,.0f} | two-phase {pol} NW={v2:>10,.0f}"
                  f" ({100 * (v2 / vc - 1):+.2f}%)  [p=42 const: {table[42]:,.0f}]")


def part_d():
    print("\n=== Q3d: symmetric equilibrium of the const-price game (2 and 4 stores, c=18 and 21.86) ===")
    for n_riv in (1, 3):
        for c in (18.0, 21.857):
            for T in T_LIST:
                p = 42
                seen = []
                for _ in range(12):
                    (bp, _), _ = best_const(T, [M.const(p)] * n_riv, c=c, prices=range(25, 50))
                    seen.append(bp)
                    if bp == p:
                        break
                    p = bp
                m = duel(T, M.const(p), [M.const(p)] * n_riv, c=c)
                print(f"{n_riv + 1} stores c={c:.2f} T={T:>3}: BR path {seen} -> eq price ~{p};"
                      f" each NW={m.net_worth_delta(0):,.0f}")


def part_e():
    print("\n=== Q3e: sensitivity to organiser settings (us vs 1 rival@42, T=50): best const price & gain ===")
    from bot.training.simulator.rules import GameRules
    import dataclasses
    base = GameRules()
    for label, kw in [("default", {}), ("ratingDeltaScale=0.15", dict(rating_delta_scale=0.15)),
                      ("ratingDeltaScale=0.01", dict(rating_delta_scale=0.01)),
                      ("k=2", dict(demand_elasticity_k=2.0)), ("k=4", dict(demand_elasticity_k=4.0)),
                      ("dpc=3", dict(demand_per_customer=3.0)),
                      ("reward=0.1,penalty=0.25", dict(fulfillment_reward_scale=0.1, stockout_penalty_scale=0.25))]:
        rules = dataclasses.replace(base, **kw)
        R = rules.demand_elasticity_k * M.AVG_WHOLESALE
        pstat = round((R + 18) / 2)
        out = []
        for T in (50, 200):
            res = []
            for p in range(15, int(R)):
                g = M.mini_map([POP], [[0, 1]], [400, 400])
                m = M.run(g, {0: 0, 1: 1}, T, {0: M.const(p), 1: M.const(pstat)},
                          {0: ("oracle", 18.0), 1: ("oracle", 18.0)}, rules=rules)
                res.append((p, m.net_worth_delta(0)))
            bp, bv = max(res, key=lambda x: x[1])
            v_stat = dict(res)[pstat]
            out.append(f"T={T}: p*={bp} vs static {pstat} gain {100 * (bv / v_stat - 1):+.1f}%")
        print(f"{label:<26} R={R:6.2f}  " + " | ".join(out))


if __name__ == "__main__":
    parts = sys.argv[1:] or ["a", "b", "c", "d", "e"]
    for p in parts:
        globals()[f"part_{p}"]()
