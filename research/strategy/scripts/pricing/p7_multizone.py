"""Q7: multi-zone stores — shared shelf, shared rating, one price.

Map used: Malachite-like store X serving zone A (pop 450) and zone B (pop 350).
"""
import market as M

R = M.R_DEFAULT


def build(n_rivals_a, n_rivals_b, x_multi=True):
    # store 0 = X; rivals in A: 1..na ; rivals in B: na+1..na+nb
    na, nb = n_rivals_a, n_rivals_b
    za = [0] + list(range(1, na + 1))
    zb = ([0] if x_multi else []) + list(range(na + 1, na + nb + 1))
    shelves = [440] + [440] * (na + nb)
    return M.mini_map([450, 350], [za, zb], shelves), na, nb


def run(T, x_price, ra_price, rb_price, na, nb, x_multi=True, c=18.0):
    g, na, nb = build(na, nb, x_multi)
    n = 1 + na + nb
    pols = {0: M.const(x_price) if isinstance(x_price, int) else x_price}
    for i in range(1, na + 1):
        pols[i] = M.const(ra_price)
    for i in range(na + 1, n):
        pols[i] = M.const(rb_price)
    return M.run(g, {i: i for i in range(n)}, T, pols, {i: ("oracle", c) for i in range(n)})


def main():
    print("=== Q7a: multi-zone X (A:450 + B:350) vs same store single-zone (A only); rivals @40, X best const ===")
    for na, nb in ((1, 1), (3, 3), (1, 0), (0, 1), (0, 0)):
        for multi in (False, True):
            if not multi and na == 0:
                continue
            best = max(((p, run(50, p, 40, 40, na, nb, multi).net_worth_delta(0)) for p in range(30, 56)),
                       key=lambda x: x[1])
            print(f"rivals A={na} B={nb} multi={multi!s:<5}: best p={best[0]} NW(T=50)={best[1]:>9,.0f}")

    print("\n=== Q7b: dilution — X contested in A (rival@33), monopolist in B; X @42 vs single-zone store @42 ===")
    for T in (50, 200):
        m_multi = run(T, 42, 33, 0, 1, 0, True)
        m_single = run(T, 42, 33, 0, 1, 0, False)
        hm, hs = m_multi.hist[0]["stores"][0], m_single.hist[0]["stores"][0]
        print(f"T={T}: multi-zone X rating {m_multi.eng.store_rating[0]:.3f} (tick-1 Δ {hm['rating_after'] - 3:+.4f}); "
              f"single-zone rating {m_single.eng.store_rating[0]:.3f} (tick-1 Δ {hs['rating_after'] - 3:+.4f})")

    print("\n=== Q7c: one price for two different markets — X vs rival@33 in A and rival@48 in B, T=50/200 ===")
    for T in (50, 200):
        res = [(p, run(T, p, 33, 48, 1, 1, True).net_worth_delta(0)) for p in range(30, 56)]
        bp, bv = max(res, key=lambda x: x[1])
        print(f"T={T}: best single price {bp} NW={bv:,.0f}; p=42 -> {dict(res)[42]:,.0f}")

    print("\n=== Q7d: shelf binding for multi-zone monopolies (from p1): Badlands (M=1185, shelf 400) ===")
    for p in (42, 43, 44, 45, 46):
        w = M.willing(1185, p, R)
        print(f"p={p}: willing {w} -> sold {min(400, w)} profit@18 {(p - 18) * min(400, w):,}")


if __name__ == "__main__":
    main()
