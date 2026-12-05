"""Q3/Q4: optimal dynamic price path (finite-horizon DP) and endgame liquidation.

(a) Last-tick liquidation: with stock S on the shelf and no future, maximise
    p*min(S, willing(p)) + 18*(S - sold). Shows the optimum does NOT fall with S.
(b) Finite-horizon DP over (our rating, rival rating) for a 2-store zone (pop 400),
    rival at a fixed price, both fully supplied. Value = sum of (p - c)*units.
    The DP policy is then replayed in the exact engine (market.py) and compared with
    the best constant / two-phase policies from p3.
"""
import sys
import numpy as np
import market as M
from bot.training.simulator.rules import java_round

R = M.R_DEFAULT


def part_a():
    print("=== Q4a: last-tick price for a store holding S units (M=300 willing pool, NW value 18/unit) ===")
    Mx = 300
    for S in (20, 50, 80, 108, 150, 200, 300, 400):
        best = max(range(1, 67), key=lambda p: p * min(S, M.willing(Mx, p, R)) + 18 * (S - min(S, M.willing(Mx, p, R))))
        sold = min(S, M.willing(Mx, best, R))
        fire = 25
        sold_f = min(S, M.willing(Mx, fire, R))
        print(f"S={S:>3}: best last-tick price {best} sells {sold:>3}, NW={best * sold + 18 * (S - sold):>6}"
              f" | fire-sale @25 sells {sold_f:>3}, NW={fire * sold_f + 18 * (S - sold_f):>6}")
    print("-> optimum = max((R+18)/2, stock-clearing price); never below ~42 at default settings.")


def dp(T, rival_price, c=18.0, pop=400, prices=range(25, 50), step=0.01, delta_scale=0.05):
    grid = np.round(np.arange(0.5, 5.0 + 1e-9, step), 4)
    n = len(grid)
    r0, r1 = np.meshgrid(grid, grid, indexing="ij")
    tot = r0 + r1
    jr = lambda x: np.floor(x + 0.5)
    c0 = jr(pop * r0 / tot)
    c1 = jr(pop * r1 / tot)
    m0 = jr(c0 * 1.5)
    m1 = jr(c1 * 1.5)
    u1 = jr(m1 * max(0.0, 1 - rival_price / R))
    V = np.zeros((n, n))
    policy = np.zeros((T + 1, n, n), dtype=np.int16)
    for t in range(T, 0, -1):
        bestV = np.full((n, n), -1e18)
        bestP = np.zeros((n, n), dtype=np.int16)
        for p in prices:
            u0 = jr(m0 * max(0.0, 1 - p / R))
            reward = (p - c) * u0
            units = u0 + u1
            avg = np.where(units > 0, (p * u0 + rival_price * u1) / np.maximum(units, 1), 0)
            both = (u0 > 0) & (u1 > 0) & (avg > 0)
            d0 = np.where(both, delta_scale * (avg - p) / np.where(avg > 0, avg, 1), 0) + np.where(u0 > 0, 0.004, 0)
            d1 = np.where(both, delta_scale * (avg - rival_price) / np.where(avg > 0, avg, 1), 0) + np.where(u1 > 0, 0.004, 0)
            n0 = np.clip(r0 + d0, 0.5, 5.0)
            n1 = np.clip(r1 + d1, 0.5, 5.0)
            # bilinear interpolation of V at (n0, n1)
            f0 = (n0 - 0.5) / step
            f1 = (n1 - 0.5) / step
            i0 = np.clip(np.floor(f0).astype(int), 0, n - 2)
            i1 = np.clip(np.floor(f1).astype(int), 0, n - 2)
            a0 = f0 - i0
            a1 = f1 - i1
            cont = (V[i0, i1] * (1 - a0) * (1 - a1) + V[i0 + 1, i1] * a0 * (1 - a1)
                    + V[i0, i1 + 1] * (1 - a0) * a1 + V[i0 + 1, i1 + 1] * a0 * a1)
            tot_v = reward + cont
            better = tot_v > bestV
            bestV = np.where(better, tot_v, bestV)
            bestP = np.where(better, p, bestP)
        V = bestV
        policy[t] = bestP
    return grid, V, policy


def replay(grid, policy, T, rival_price, c=18.0, pop=400):
    def pol(m, sid, t):
        r = m.eng.store_rating
        i0 = int(round((r[0] - 0.5) / (grid[1] - grid[0])))
        i1 = int(round((r[1] - 0.5) / (grid[1] - grid[0])))
        return int(policy[t, i0, i1])
    g = M.mini_map([pop], [[0, 1]], [400, 400])
    m = M.run(g, {0: 0, 1: 1}, T, {0: pol, 1: M.const(rival_price)},
              {0: ("oracle", c), 1: ("oracle", c)})
    path = [m.hist[t]["stores"][0]["price"] for t in range(T)]
    return m, path


def part_b():
    print("\n=== Q3/Q4b: finite-horizon DP optimal price path vs 1 fixed rival (pop 400, c=18) ===")
    for rival_price in (42, 33):
        for T in (16, 50, 100, 200):
            grid, V, policy = dp(T, rival_price)
            i3 = int(round((3.0 - 0.5) / 0.01))
            m, path = replay(grid, policy, T, rival_price)
            # compare with const 42 and best const
            g = M.mini_map([400], [[0, 1]], [400, 400])
            consts = {}
            for p in range(25, 50):
                mm = M.run(g, {0: 0, 1: 1}, T, {0: M.const(p), 1: M.const(rival_price)},
                           {0: ("oracle", 18.0), 1: ("oracle", 18.0)})
                consts[p] = mm.net_worth_delta(0)
            bp = max(consts, key=consts.get)
            comp = path if T <= 16 else [path[i] for i in range(0, T, max(1, T // 16))] + [path[-1]]
            print(f"rival@{rival_price} T={T:>3}: DP value(grid)={V[i3, i3]:,.0f}  replay NW={m.net_worth_delta(0):,.0f}"
                  f"  best const p={bp} NW={consts[bp]:,.0f} ({100 * (m.net_worth_delta(0) / consts[bp] - 1):+.2f}%)"
                  f"  const42 NW={consts[42]:,.0f}")
            print(f"     DP price path (sampled): {comp}   final ratings us={m.eng.store_rating[0]:.2f}"
                  f" rival={m.eng.store_rating[1]:.2f}")


def part_c():
    print("\n=== Q4c: when to switch to the static price — value of rating vs remaining ticks ===")
    # marginal value of +0.1 rating with L ticks left, symmetric 2-store zone at 3.0/3.0, rival@42, c=18
    for L in (1, 2, 3, 5, 10, 20, 50, 100):
        g = M.mini_map([400], [[0, 1]], [400, 400])
        base = M.run(g, {0: 0, 1: 1}, L, {0: M.const(42), 1: M.const(42)},
                     {0: ("oracle", 18.0), 1: ("oracle", 18.0)}).net_worth_delta(0)
        up = M.run(g, {0: 0, 1: 1}, L, {0: M.const(42), 1: M.const(42)},
                   {0: ("oracle", 18.0), 1: ("oracle", 18.0)}, init_ratings={0: 3.1}).net_worth_delta(0)
        # cost of one tick at 38 instead of 42 (gains ~+0.0047 rating vs a rival at 42)
        one = M.run(g, {0: 0, 1: 1}, L, {0: (lambda m, s, t: 38 if t == 1 else 42), 1: M.const(42)},
                    {0: ("oracle", 18.0), 1: ("oracle", 18.0)}).net_worth_delta(0)
        print(f"L={L:>3} ticks left: +0.1 rating worth {up - base:>7,.0f};  pricing 38 instead of 42 for one tick"
              f" (then 42) changes NW by {one - base:>+6,.0f}")


if __name__ == "__main__":
    for p in sys.argv[1:] or ["a", "b", "c"]:
        globals()[f"part_{p}"]()
