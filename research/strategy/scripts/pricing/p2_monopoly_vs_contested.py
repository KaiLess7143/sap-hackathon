"""Q2: monopoly vs contested zone; rating is irrelevant for a single-zone monopolist.

All runs: Sandsong-like zone (pop 450), shelves 440, oracle supply (deliver exactly the
willing demand), unit cost c. Profit = net-worth delta (revenue - goods + 18*stock).
"""
import market as M

T_LIST = [16, 50, 100, 200, 500]


def scenario(n_active, n_dead, T, our_price=42, rival_price=42, c=18.0, pop=450):
    n = n_active + n_dead
    g = M.mini_map([pop], [list(range(n))], [440] * n)
    owners = {i: i for i in range(n)}
    pol = {0: M.const(our_price)}
    sup = {0: ("oracle", c)}
    for i in range(1, n_active):
        pol[i] = M.const(rival_price)
        sup[i] = ("oracle", c)
    for i in range(n_active, n):
        pol[i] = M.const(0)          # never priced, never stocked (e.g. naive bot whose contract was rejected)
        sup[i] = ("none", c)
    m = M.run(g, owners, T, pol, sup)
    return m


def main():
    print("=== Q2a: our profit (NW delta, c=18, our price 42) by zone structure, pop 450 ===")
    print(f"{'structure':<38}" + "".join(f"T={T:>4}".rjust(12) for T in T_LIST) + "   final rating(T=50)")
    cases = [("monopoly (1 owned store)", 1, 0), ("1 dead rival store (owned, no stock)", 1, 1),
             ("2 dead rival stores", 1, 2), ("2 active @42 (us + 1 rival)", 2, 0),
             ("3 active @42", 3, 0), ("4 active @42", 4, 0)]
    for name, a, d in cases:
        vals = []
        for T in T_LIST:
            m = scenario(a, d, T)
            vals.append(m.net_worth_delta(0))
            if T == 50:
                r50 = m.eng.store_rating[:a + d]
        print(f"{name:<38}" + "".join(f"{v:>12,.0f}" for v in vals) + "   " + ", ".join(f"{r:.2f}" for r in r50))

    print("\n=== Q2b: monopolist ignores rating — profit identical whatever its rating/fulfillment ===")
    for r0 in (0.5, 3.0, 5.0):
        g = M.mini_map([450], [[0]], [440])
        m = M.run(g, {0: 0}, 50, {0: M.const(42)}, {0: ("oracle", 18.0)}, init_ratings={0: r0})
        print(f"initial rating {r0}: NW delta = {m.net_worth_delta(0):,.0f}")
    # monopolist with chronic under-supply: rating collapses, customers do not
    g = M.mini_map([450], [[0]], [440])
    m = M.run(g, {0: 0}, 50, {0: M.const(42)}, {0: ("q:120", 18.0)})
    print(f"monopolist supplying only 120/tick (fulfillment ~50%): final rating {m.eng.store_rating[0]:.2f},"
          f" willing demand last tick {m.hist[-1]['stores'][0]['willing']} (unchanged) ")

    print("\n=== Q2c: monopolist optimal price per cost (no rating term) and cost sensitivity, T=50 ===")
    for c in (18, 21.857, 24):
        best = max(((p, scenario(1, 0, 50, our_price=p, c=c).net_worth_delta(0)) for p in range(30, 60)),
                   key=lambda x: x[1])
        r33 = scenario(1, 0, 50, our_price=33, c=c).net_worth_delta(0)
        print(f"c={c:6.3f}: best p={best[0]} profit={best[1]:,.0f};  p=R/2=33 -> {r33:,.0f}"
              f" ({100 * (r33 / best[1] - 1):+.1f}%)")

    print("\n=== Q2d: profit per tick per zone pop (monopoly, p*=(R+c)/2, c=18) — value of a monopoly zone ===")
    for z in M.DEFAULT_MAP.zones:
        Mx = M.java_round(z.population * 1.5)
        p, v = M.static_opt_price(Mx, 10 ** 9, 18)
        print(f"{z.name:<18} pop={z.population} -> p={p} {v:,.0f}/tick  x50={50 * v:,.0f}  x16={16 * v:,.0f}")


if __name__ == "__main__":
    main()
