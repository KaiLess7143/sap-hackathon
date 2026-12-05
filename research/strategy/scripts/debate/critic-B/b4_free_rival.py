"""Critic B / test 4: what a co-zone rival selling at price 0 (never set a price) or at a
naive low price does to us over 50 ticks, and the best response.
Duopoly zone, pop 400 (doc 02's p6 setup), oracle supply for us at c=20.4 (cancel-cycle
Sandfire), rival supply = fixed flow f/tick or oracle.  Engine = validated sim.
Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../pricing" python b4_free_rival.py
"""
import sys
sys.path.insert(0, "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/pricing")
import market as M

C = 20.4
T = 50


def sim(our, rival_price, rival_supply, pop=400, T=T):
    g = M.mini_map([pop], [[0, 1]], [400, 400])
    m = M.run(g, {0: 0, 1: 1}, T, {0: our, 1: M.const(rival_price)},
              {0: ("oracle", C), 1: rival_supply}, first_delivery_tick={0: 2, 1: 2})
    sold = sum(h["stores"][0]["sold"] for h in m.hist)
    r10 = m.hist[9]["stores"][0]["rating_after"]
    return m.net_worth_delta(0), m.eng.store_rating[0], m.eng.store_rating[1], sold, r10


def main():
    ours = [("const 44", M.const(44)), ("const 40", M.const(40)), ("const 33", M.const(33)),
            ("const 25", M.const(25)), ("shield 66 always", M.const(66))]
    rivals = [("rival @44 oracle (normal)", 44, ("oracle", C)),
              ("rival @0, 50/tick", 0, ("q:50", 18.0)),
              ("rival @0, 100/tick", 0, ("q:100", 18.0)),
              ("rival @0, 150/tick (live game C)", 0, ("q:150", 18.0)),
              ("rival @0, oracle (sells whole pool)", 0, ("oracle", 18.0)),
              ("rival @21 oracle (naive 1.2x18)", 21, ("oracle", 18.0)),
              ("rival @28, 60/tick (naive_retry)", 28, ("q:60", 18.0)),
              ("rival dead (owned, no stock)", 30, ("none", 18.0))]
    mono = M.run(M.mini_map([400], [[0]], [400]), {0: 0}, T, {0: M.const(44)}, {0: ("oracle", C)})
    print(f"monopoly reference (pop 400, p=44): NW {mono.net_worth_delta(0):,.0f}")
    for rn, rp, rs in rivals:
        print(f"\n## {rn}")
        for on, op in ours:
            nw, r_us, r_riv, sold, r10 = sim(op, rp, rs)
            print(f"  us {on:<18} NW {nw:>9,.0f}  sold {sold:>5}  our rating t10 {r10:.2f} final {r_us:.2f}  rival {r_riv:.2f}")
    # per-tick penalty identity: delta_us = -0.05 * f/u  (independent of our price)
    print("\nidentity check: rival free sells f, we sell u at any p>0 -> price term = -0.05*f/u")
    for f, u in ((150, 90), (150, 50), (50, 90)):
        print(f"  f={f} u={u}: {-0.05 * f / u:+.4f}/tick")


if __name__ == "__main__":
    main()
