"""Q5: zone-average externalities and manipulation.

(a) Price-dumping attack: sell at p_low for K ticks (rival rating crashes because the
    price term is unbounded below), then harvest at p2.
(b) A rival selling at price 0 (stock but no price set) — effect on OUR rating.
(c) Two own stores in one zone: "raise the average" with a high-priced decoy store,
    or pause / dump with one of them.
(d) SAFE intel: recover the zone average (and rival price) from our own rating delta.
"""
import sys
import market as M

R = M.R_DEFAULT


def duel(T, pols, sup=None, pop=400, init=None, c=18.0):
    n = len(pols)
    g = M.mini_map([pop], [list(range(n))], [400] * n)
    owners = {i: i for i in range(n)}
    supply = {i: (sup or {}).get(i, ("oracle", c)) for i in range(n)}
    return M.run(g, owners, T, dict(enumerate(pols)), supply, init_ratings=init)


def phase(p1, K, p2):
    return lambda m, s, t: p1 if t <= K else p2


def part_a():
    print("=== Q5a: dumping attack (p_low for K ticks, then p2) vs best constant, c=18 ===")
    scen = {"1 rival@42": [M.const(42)], "1 rival@33": [M.const(33)], "3 rivals@42": [M.const(42)] * 3}
    for name, rivals in scen.items():
        for T in (50, 100, 200, 500):
            consts = {p: duel(T, [M.const(p)] + rivals).net_worth_delta(0) for p in range(26, 46)}
            bc = max(consts, key=consts.get)
            best = None
            for p1 in (1, 5, 10, 15, 18, 20, 22, 25, 30):
                for K in (1, 2, 3, 5, 8, 10, 15, 20, 30, 40, 60, 80, 120):
                    if K >= T:
                        continue
                    for p2 in range(34, 44):
                        v = duel(T, [phase(p1, K, p2)] + rivals).net_worth_delta(0)
                        if best is None or v > best[1]:
                            best = ((p1, K, p2), v)
            (p1, K, p2), v = best
            m = duel(T, [phase(p1, K, p2)] + rivals)
            r_at_K = m.hist[K - 1]["stores"]
            print(f"{name:<12} T={T:>3}: best const p={bc} NW={consts[bc]:>10,.0f} | best dump {best[0]} "
                  f"NW={v:>10,.0f} ({100 * (v / consts[bc] - 1):+6.2f}%) | after dump: us={r_at_K[0]['rating_after']:.2f} "
                  f"rival={r_at_K[1]['rating_after']:.2f}")
    # anatomy of a pure p=1 dump vs rival@42
    print("\n  anatomy: us @1 for 10 ticks vs rival@42 (rating per tick)")
    m = duel(30, [phase(1, 10, 42), M.const(42)])
    for h in m.hist[:12]:
        s0, s1 = h["stores"][0], h["stores"][1]
        print(f"   t={h['tick']:>2} us p={s0['price']:>2} sold={s0['sold']:>3} r={s0['rating_after']:.3f} | "
              f"rival sold={s1['sold']:>3} r={s1['rating_after']:.3f}")


def part_b():
    print("\n=== Q5b: a rival selling at price 0 (unpriced stock) — our rating delta per tick (us @42) ===")
    for q in (0, 5, 10, 20, 50, 100, 200):
        sup = {0: ("oracle", 18.0), 1: (f"q:{q}", 18.0) if q else ("none", 18.0)}
        m = duel(1, [M.const(42), M.const(0)], sup=sup)
        s0, s1 = m.hist[0]["stores"][0], m.hist[0]["stores"][1]
        print(f"free rival sells {s1['sold']:>3} @0: our sold={s0['sold']} rating 3.000 -> {s0['rating_after']:.4f}"
              f" (fulfilment part +0.004); rival -> {s1['rating_after']:.4f}")
    # naive-bot style: owned store never priced & never stocked
    m = duel(50, [M.const(42), M.const(0)], sup={0: ("oracle", 18.0), 1: ("none", 18.0)})
    print(f"dead rival (no price, no stock) over 50 ticks: rival rating {m.eng.store_rating[1]:.2f}, ours "
          f"{m.eng.store_rating[0]:.2f}; our NW {m.net_worth_delta(0):,.0f} (price term 0: only 1 seller)")


def part_c():
    print("\n=== Q5c: two own stores X,Y in a 4-store zone (rivals A,B @38); team NW = X+Y ===")
    for T in (50, 200):
        rows = []
        variants = {
            "X=Y=40 (baseline)": (M.const(40), M.const(40)),
            "X=Y=42": (M.const(42), M.const(42)),
            "X decoy 60, Y 40": (M.const(60), M.const(40)),
            "X decoy 64, Y 40": (M.const(64), M.const(40)),
            "X paused 66 (no sales), Y 40": (M.const(66), M.const(40)),
            "X 36, Y 44 (split)": (M.const(36), M.const(44)),
            "X dump 10 x20t then 40, Y 40": (phase(10, 20, 40), M.const(40)),
            "X dump 10 x20t, Y paused 66 x20t": (phase(10, 20, 40), phase(66, 20, 40)),
        }
        for name, (px, py) in variants.items():
            m = duel(T, [px, py, M.const(38), M.const(38)])
            nw = m.net_worth_delta(0) + m.net_worth_delta(1)
            r = m.eng.store_rating
            rows.append((name, nw, r))
        base = rows[0][1]
        for name, nw, r in rows:
            print(f"T={T:>3} {name:<34} team NW={nw:>10,.0f} ({100 * (nw / base - 1):+6.2f}%)  ratings X={r[0]:.2f}"
                  f" Y={r[1]:.2f} A={r[2]:.2f} B={r[3]:.2f}")
    print("\n  'raise the average' arithmetic (one tick): Y sells 54@40, A,B sell 60@38 each, decoy X sells k@64")
    for k in (0, 1, 3, 5, 10):
        avg = (54 * 40 + 120 * 38 + k * 64) / (174 + k)
        print(f"   k={k:>2}: zone avg={avg:.3f}  Y price delta={0.05 * (avg - 40) / avg:+.5f}/tick"
              f"  X delta={0.05 * (avg - 64) / avg if k else 0:+.4f}/tick")


def part_d():
    print("\n=== Q5d: SAFE intel — infer zone average and rival price from our own rating change ===")
    m = duel(5, [M.const(40), M.const(35)])
    for h in m.hist:
        s0, s1 = h["stores"][0], h["stores"][1]
        will, sold = s0["willing"], s0["sold"]
        gap = sold / will - 0.8 if will else 0
        f = gap * (0.02 if gap >= 0 else 0.05) if will else 0
        padj = s0["rating_after"] - s0["rating_before"] - f
        avg = s0["price"] / (1 - padj / 0.05)
        # rival units known from leaderboard revenue delta / price, or solve with willing(customers): here use
        # avg*(u0+u1) = p0 u0 + p1 u1 and u1 = rival revenue delta / p1  ->  p1 = (avg*u0 - p0*u0 + rev1)/... :
        rev1 = s1["revenue"]                      # public: leaderboard totalRevenue delta of the rival team
        u1 = (rev1 - avg * 0) and None
        # avg*(u0+u1) = p0 u0 + rev1 -> u1 = (p0 u0 + rev1)/avg - u0 ; p1 = rev1/u1
        u1 = (s0["price"] * sold + rev1) / avg - sold
        p1 = rev1 / u1
        print(f"t={h['tick']}: our Δr={s0['rating_after'] - s0['rating_before']:+.6f} fulfil={f:+.4f} -> "
              f"inferred avg={avg:.3f}; rival units={u1:.2f} price={p1:.2f} (truth {s1['sold']} @ {s1['price']})")


def dump_limited(T, K, q, p2, rivals, c=18.0, p_low=1, pop=400):
    """p_low with only q units/tick delivered during the dump (cheaper attack), oracle after."""
    n = 1 + len(rivals)
    g = M.mini_map([pop], [list(range(n))], [400] * n)
    m = M.Market(g, {i: i for i in range(n)}, T)
    for t in range(1, T + 1):
        prices = {0: p_low if t <= K else p2}
        for i, rp in enumerate(rivals, start=1):
            prices[i] = rp(m, i, t)
        for s, p in prices.items():
            m.eng.store_price[s] = p
        deliv = {}
        for s in range(n):
            if s == 0 and t <= K:
                need = q - m.eng.store_stock[0] if q is not None else m.forecast_willing(0, p_low) - m.eng.store_stock[0]
            else:
                need = m.forecast_willing(s, prices[s]) - m.eng.store_stock[s]
            if need > 0:
                deliv[s] = (need, c)
        m.step(prices, deliv)
    return m


def part_e():
    print("\n=== Q5e: cheaper dump — p=1 but only q units/tick for K ticks, then p2=40; vs 1 rival@42 ===")
    for c in (18.0, 21.857):
        for T in (50, 100, 200):
            base = duel(T, [M.const(40), M.const(42)], c=c).net_worth_delta(0)
            best = None
            for q in (10, 25, 50, 100, 150, 200, None):
                for K in (2, 3, 5, 8, 10, 15, 20, 25, 30):
                    if K >= T:
                        continue
                    m = dump_limited(T, K, q, 40, [M.const(42)], c=c)
                    v = m.net_worth_delta(0)
                    if best is None or v > best[0]:
                        best = (v, q, K, m.hist[K - 1]["stores"][1]["rating_after"], m.eng.store_rating[1])
            v, q, K, rk, rT = best
            print(f"c={c:.2f} T={T:>3}: const40 NW={base:>9,.0f} | best limited dump q={q} K={K} NW={v:>9,.0f}"
                  f" ({100 * (v / base - 1):+6.2f}%) rival rating after dump {rk:.2f}, at end {rT:.2f}")
    print("\n  rival rating after K ticks of p=1 dumping with q units/tick (rival@42, start 3.0):")
    for q in (10, 25, 50, 100, None):
        m = dump_limited(30, 30, q, 40, [M.const(42)])
        traj = [m.hist[k]["stores"][1]["rating_after"] for k in (0, 4, 9, 14, 19, 29)]
        cost = sum(h["stores"][0]["sold"] for h in m.hist) * (18 - 1)
        print(f"   q={str(q):>4}: rating after 1,5,10,15,20,30 ticks = " + ", ".join(f"{x:.2f}" for x in traj)
              + f"   (dump loss ~{cost:,.0f} over 30 ticks)")


def part_f():
    print("\n=== Q5f: cash needed for the full dump (1, 15, 38) vs rival@42, and break-even tick vs const 40 ===")
    for c in (18.0, 21.857):
        T = 200
        md = duel(T, [phase(1, 15, 38), M.const(42)], c=c)
        mc = duel(T, [M.const(40), M.const(42)], c=c)
        cum_d = cum_c = 0.0
        min_cash = 0.0
        be = None
        for hd, hc in zip(md.hist, mc.hist):
            sd, sc = hd["stores"][0], hc["stores"][0]
            cum_d += sd["revenue"] - sd["sold"] * c
            cum_c += sc["revenue"] - sc["sold"] * c
            min_cash = min(min_cash, cum_d)
            if be is None and hd["tick"] > 15 and cum_d >= cum_c:
                be = hd["tick"]
        print(f"c={c:.2f}: deepest cumulative cash hole {min_cash:,.0f} (needs that much spare cash); "
              f"dump overtakes const-40 at tick {be}")

    print("\n=== Q5g: DEFENCE — a rival dumps @1 for 15 ticks then prices 38; our responses (T=100, c=18) ===")
    dumper = phase(1, 15, 38)
    shield = lambda m, s, t: 66 if t <= 15 else 40
    match = lambda m, s, t: 20 if t <= 15 else 40
    for name, pol in (("keep 40", M.const(40)), ("shield 66 during dump", shield), ("drop to 20 during dump", match)):
        for T in (50, 100):
            m = duel(T, [pol, dumper])
            print(f"T={T:>3} {name:<24}: our NW={m.net_worth_delta(0):>9,.0f} rating after dump "
                  f"{m.hist[14]['stores'][0]['rating_after']:.2f}, dumper {m.hist[14]['stores'][1]['rating_after']:.2f};"
                  f" dumper NW={m.net_worth_delta(1):,.0f}")


if __name__ == "__main__":
    for p in sys.argv[1:] or ["b", "c", "d", "a"]:
        globals()[f"part_{p}"]()
