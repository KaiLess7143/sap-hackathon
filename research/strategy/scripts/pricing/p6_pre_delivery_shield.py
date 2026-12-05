"""Q6: stockout-penalty asymmetry — shield rating with price >= R while the shelf is empty,
and 'price-to-stock' (raise price to the clearing price when stock < willing demand).

Timeline (manual "Contract lifecycle"): earliest contract is submitted at tick 0
(PLAYING starts, tick counter 0) -> activates in tick 1 -> first delivery tick 2.
So EVERY store is empty in tick 1; a bot that reacts one tick late is empty in ticks 1-2,
a queued contract adds more.
"""
import math
import market as M

R = M.R_DEFAULT
SHIELD = math.ceil(R)   # 66: willing demand = 0 -> fulfilment adj 0, no sales -> price adj 0


def run(T, first_delivery, shield, rival_first=2, rival_shield=True, our_price=40, rival_price=40, pop=400):
    g = M.mini_map([pop], [[0, 1]], [400, 400])

    def pol(fd, sh, p):
        return lambda m, s, t: (SHIELD if (sh and t < fd) else p)

    m = M.run(g, {0: 0, 1: 1}, T, {0: pol(first_delivery, shield, our_price), 1: pol(rival_first, rival_shield, rival_price)},
              {0: ("oracle", 18.0), 1: ("oracle", 18.0)}, first_delivery_tick={0: first_delivery, 1: rival_first})
    return m


def main():
    print("=== Q6a: rating after the empty ticks (rival: first delivery t=2, shielded) ===")
    for fd in (2, 3, 4, 6):
        for sh in (False, True):
            m = run(50, fd, sh)
            r_fd = m.hist[fd - 2]["stores"][0]["rating_after"]
            print(f"first delivery t={fd} shield={'yes' if sh else 'no '}: rating after empty ticks {r_fd:.3f};"
                  f" T=50 NW={m.net_worth_delta(0):>9,.0f}  T=200 NW={run(200, fd, sh).net_worth_delta(0):>9,.0f}"
                  f"  final rating(T=50) {m.eng.store_rating[0]:.3f} vs rival {m.eng.store_rating[1]:.3f}")
    print("\n=== Q6b: unpriced store (price 0) before stock: same -0.04/tick; the naive 'set price late' bot ===")
    g = M.mini_map([400], [[0, 1]], [400, 400])
    m = M.run(g, {0: 0, 1: 1}, 3, {0: M.const(0), 1: M.const(40)}, {0: ("none", 18), 1: ("none", 18)})
    print("ratings after 3 empty ticks: unpriced", round(m.eng.store_rating[0], 3), " priced@40", round(m.eng.store_rating[1], 3))

    print("\n=== Q6c: price-to-stock when supply is short (stock S < willing at p=42), one tick, 2-store zone ===")
    Mx = 300
    for S in (30, 60, 90):
        for p in (42, round(R * (1 - S / Mx))):
            w = M.willing(Mx, p, R)
            sold = min(S, w)
            f = sold / w - 0.8 if w else 0
            adj = f * (0.02 if f >= 0 else 0.05) if w else 0
            print(f"S={S:>3} p={p:>2}: willing={w:>3} sold={sold:>3} revenue={p * sold:>5} fulfilment adj={adj:+.4f}")
    print("-> clearing price p = R*(1 - S/M) earns more AND turns a penalty into +0.004 (SAFE).")

    print("\n=== Q6d: shield during a supply gap mid-game (2 empty ticks at t=20-21), T=50 ===")
    for sh in (False, True):
        g = M.mini_map([400], [[0, 1]], [400, 400])
        gap = {20, 21}
        pol = (lambda m, s, t: SHIELD if (sh and t in gap) else 40)
        mm = M.Market(g, {0: 0, 1: 1}, 50)
        for t in range(1, 51):
            prices = {0: pol(mm, 0, t), 1: 40}
            for s, p in prices.items():
                mm.eng.store_price[s] = p
            deliv = {}
            for s in (0, 1):
                if s == 0 and t in gap:
                    continue
                need = mm.forecast_willing(s, prices[s]) - mm.eng.store_stock[s]
                if need > 0:
                    deliv[s] = (need, 18.0)
            mm.step(prices, deliv)
        print(f"shield={sh}: rating after gap {mm.hist[21]['stores'][0]['rating_after']:.3f}, final {mm.eng.store_rating[0]:.3f},"
              f" NW={mm.net_worth_delta(0):,.0f}")


if __name__ == "__main__":
    main()
