"""S2 - end-of-game contract valuation and floor-rounding (hypothesis 6, 7).

a) For a 50-tick game (d=5) signs ONE contract (Sandfire, 18/unit, q=10) at
   every submit tick c near the end, runs the validated engine to the final
   tick N and reports: deliveries received, contract value counted in the
   final score, and the score delta vs. not signing, under two assumptions for
   the delivered goods: (i) unsold -> valued at 18 in net worth,
   (ii) all sold at 33.
b) Per-tick score dynamics of a live contract (why signing late never adds
   score by itself).
c) Floor rounding of the penalty: max gain per contract and which penalty
   settings make small contracts penalty-free.
"""
from __future__ import annotations

from common import make_engine, java_refund, store_index, max_duration

N = 50
Q, P = 10, 18


def run(submit_tick: int, sell_price: int | None):
    eng = make_engine(playing_ticks=N)
    sid = store_index(eng.map, "Ginger Salt Shop")
    eng.store_owner[sid] = 0
    eng.teams[0].owned_stores.add(sid)
    eng.set_price(0, sid, 1_000_000)
    sup = min(eng.map.suppliers, key=lambda s: s.price_per_unit).id
    base = eng.net_worth(0)
    cid = None
    while eng.phase == "PLAYING":
        if eng.tick == submit_tick:
            cid = eng.sign_contract(0, sid, sup, Q, P, max_duration(N))
            assert cid is not None
        eng.step_tick()
    c = eng.teams[0].contracts[cid]
    delivered = eng.store_stock[sid]
    contract_val = c.cancellation_value(eng.tick) if c.status in ("QUEUED", "ACTIVE") else 0
    nw = eng.net_worth(0)
    delta_unsold = nw - base
    delta_sold = None
    if sell_price is not None:
        # same goods sold at sell_price instead of sitting at 18
        delta_sold = delta_unsold + delivered * (sell_price - 18)
    return dict(c=submit_tick, status=c.status, start=c.start_tick, end=c.end_tick, delivered=delivered,
                value=contract_val, cost=c.original_cost, d_unsold=delta_unsold, d_sold=delta_sold)


def main():
    d = max_duration(N)
    print(f"=== S2.a  One contract (q={Q}, {P}/unit, d={d}) signed after tick c, game ends at N={N} ===")
    print(f"{'c':>3} {'status@N':>9} {'start':>5} {'endTick':>7} {'units':>5} {'value@N':>7} {'cost':>5} "
          f"{'dScore unsold(18)':>17} {'dScore sold@33':>14}")
    for c in range(N - 7, N):
        r = run(c, 33)
        print(f"{r['c']:>3} {r['status']:>9} {str(r['start']):>5} {r['end']:>7} {r['delivered']:>5} {r['value']:>7} "
              f"{r['cost']:>5} {r['d_unsold']:>17} {r['d_sold']:>14}")
    print("-> no submit tick makes the score go up unless the goods are SOLD above ~20.4;"
          " signing at c>=N-1 is a pure -20% loss.")

    print("\n=== S2.b  Score dynamics of one live contract (per q unit, Sandfire 18, d=5, goods unsold) ===")
    cpt = 18
    print(" submit:              cash -5*18=-90, value +0.8*90=+72           -> score -18")
    print(" activation tick:     remaining stays 5                            -> score  0")
    print(f" each delivery tick:  inventory +18, value -0.8*18=-14.4          -> score +{18-14.4:.1f}")
    print(f" expiry tick (endTick): inventory +18, value -0.8*2*18=-28.8      -> score {18-28.8:.1f}")
    print(" => cancel/keep-live at endTick-1 is strictly better than letting the contract expire.")

    print("\n=== S2.c  Floor rounding of the penalty (refund = rc - floor(rc*p/100)) ===")
    best = max(range(1, 10_000), key=lambda rc: (rc * 20 % 100) / 100)
    print(f" p=20%: max rounding gain per refund = {max((rc*20 % 100)/100 for rc in range(1, 10_000)):.2f} "
          f"(rc % 5 == 4, e.g. rc={best}); min possible rc with price>=18 is 18 -> penalty never 0")
    print(f"        5,000 contracts x 0.8 = 4,000 points max over a whole game (realistic: ~30 cancels -> ~24)")
    for p in (1, 2, 5, 10, 20):
        thr = (100 + p - 1) // p  # smallest rc with nonzero penalty
        print(f" p={p:>2}%: penalty is 0 for remainingCost < {thr:>3}  -> "
              f"q*price*remTicks < {thr}: {'possible' if thr > 18 else 'impossible'} (min rc=18*1*1)")
    # verify via java port
    assert java_refund(18, 1, 3, 10, 13, 11, 20) == 36 - 7  # rc=36 -> floor(7.2)=7
    print(" java-port check: rc=36 -> refund 29 (=36-floor(7.2))  OK")

    print("\n=== S2.d  Overflow headroom ===")
    big = 1_000_000 * 793 * 10_000
    print(f" max contract cost offered 1e6 x q 793 x d 10,000 = {big:.3e} < 9.22e18 (Long.MAX) -> no overflow;"
          " multiplyExact would only throw (400) beyond that.")


if __name__ == "__main__":
    main()
