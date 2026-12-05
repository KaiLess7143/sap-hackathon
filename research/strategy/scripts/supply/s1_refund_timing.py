"""S1 - exact contract timing + refund over-count (hypotheses 1, 2).

1. Empirically traces one contract in the validated simulator: when it
   activates, on which ticks it delivers, and its cancellation value after
   every tick (cross-checked against a literal port of
   ContractRefundCalculator.java).
2. For each cancel point k (= deliveries received before cancelling) computes
   the net cost per delivered unit, by actually cancelling in a deep copy.
3. Parametric table over playingTicks (-> max duration) and penalty percent:
   hold-to-expiry vs best "cancel after d-2 deliveries".
"""
from __future__ import annotations

import copy

from common import make_engine, java_refund, max_duration, store_index, GameRules

PRICE, QTY = 18, 10


def trace(d: int, submit_tick: int = 10, penalty: int = 20, playing_ticks: int = 200):
    eng = make_engine(playing_ticks=playing_ticks, rules=GameRules(contract_cancel_penalty_percent=penalty,
                                                                   max_contract_duration_fraction=1.0))
    sid = store_index(eng.map, "Ginger Salt Shop")  # shelf 440
    eng.store_owner[sid] = 0
    eng.teams[0].owned_stores.add(sid)
    eng.set_price(0, sid, 1_000_000)  # nobody buys -> stock == cumulative deliveries
    sup = min(eng.map.suppliers, key=lambda s: s.price_per_unit).id
    while eng.tick < submit_tick:
        eng.step_tick()
    bal0 = eng.teams[0].balance
    cid = eng.sign_contract(0, sid, sup, QTY, PRICE, d)
    c = eng.teams[0].contracts[cid]
    cost = bal0 - eng.teams[0].balance
    rows = []
    # value right after submission (still QUEUED, between ticks)
    rows.append(dict(tick=eng.tick, status=c.status, stock=eng.store_stock[sid],
                     value=c.cancellation_value(eng.tick, penalty),
                     java=java_refund(PRICE, QTY, d, c.start_tick, c.end_tick, eng.tick, penalty),
                     cancel_net=None))
    snapshots = [(eng.tick, copy.deepcopy(eng))]
    for _ in range(d + 1):
        eng.step_tick()
        rows.append(dict(tick=eng.tick, status=c.status, stock=eng.store_stock[sid],
                         value=c.cancellation_value(eng.tick, penalty),
                         # ScoringService only sums QUEUED/ACTIVE contracts
                         java=(java_refund(PRICE, QTY, d, c.start_tick, c.end_tick, eng.tick, penalty)
                               if c.status in ("QUEUED", "ACTIVE") else 0),
                         cancel_net=None))
        snapshots.append((eng.tick, copy.deepcopy(eng)))
    # actually cancel in a copy at each point
    for row, (t, snap) in zip(rows, snapshots):
        refund = snap.cancel_contract(0, cid)
        if refund is not None:
            row["cancel_net"] = cost - refund
    return c, cost, rows


def unit_cost_cancel(d: int, k: int, p: float) -> float:
    """Net cost / delivered unit, in units of offeredPrice, cancelling after k deliveries."""
    return (p * d + (1 - p) * k) / k


def main():
    print("=== S1.a  Trace of one contract: q=10, price=18, d=5, submitted between tick 10 and 11 ===")
    c, cost, rows = trace(5)
    print(f"cost={cost}  submittedTick={c.submitted_tick}  endTick={c.end_tick}  startTick={c.start_tick}")
    print(f"{'after tick':>10} {'status':>9} {'cum.deliv':>9} {'value(py)':>9} {'value(java)':>11} "
          f"{'remTicks(formula)':>17} {'deliveries left':>15} {'net cost if cancel now':>22}")
    prev_stock = 0
    for r in rows:
        if c.start_tick is not None and r["status"] == "ACTIVE":
            rem = max(0, 5 - (r["tick"] - c.start_tick))
        elif r["status"] == "QUEUED":
            rem = 5
        else:
            rem = 0
        left = max(0, c.end_tick - r["tick"]) if r["status"] in ("ACTIVE", "QUEUED") else 0
        if r["status"] == "QUEUED":
            left = max(0, c.end_tick - r["tick"] - 1)
        assert r["value"] == r["java"], r
        print(f"{r['tick']:>10} {r['status']:>9} {r['stock']//QTY:>9} {r['value']:>9} {r['java']:>11} "
              f"{rem:>17} {left:>15} {str(r['cancel_net']):>22}")
        prev_stock = r["stock"]
    delivered_ticks = c.end_tick - c.start_tick
    print(f"-> deliveries actually received if held: {delivered_ticks} of {c.duration_ticks} prepaid "
          f"(ticks {c.start_tick+1}..{c.end_tick})")
    print("-> after each ACTIVE tick the formula counts one MORE remaining tick than deliveries left.")

    print("\n=== S1.b  Net cost per delivered unit (x offeredPrice) for d=5, penalty 20% ===")
    print(" k(deliveries before cancel) | cost/unit | at price 18")
    for k in range(1, 4):
        u = unit_cost_cancel(5, k, 0.2)
        print(f" {k:>27} | {u:9.4f} | {u*18:8.2f}")
    print(f" {'hold to expiry (4)':>27} | {5/4:9.4f} | {5/4*18:8.2f}")
    # verify k=3 against engine trace
    k3 = [r for r in rows if r["status"] == "ACTIVE" and r["stock"] == 3 * QTY][0]
    print(f" engine check k=3: net cost {k3['cancel_net']} for {3*QTY} units = "
          f"{k3['cancel_net']/(3*QTY):.2f}/unit (formula {unit_cost_cancel(5,3,0.2)*18:.2f})")

    print("\n=== S1.c  Parametric: playingTicks -> max duration d; cost per delivered unit (x listed price) ===")
    print(f"{'ticks':>6} {'d':>4} | {'hold d/(d-1)':>12} | " + " | ".join(f"cancel p={p:>3}%" for p in (0, 10, 20, 30, 50))
          + " | saving@20% per unit @18")
    for T in (16, 19, 20, 29, 30, 50, 100, 200, 500):
        d = max_duration(T)
        hold = d / (d - 1) if d > 1 else float("inf")
        cells = []
        for p in (0, 10, 20, 30, 50):
            best = min((unit_cost_cancel(d, k, p / 100) for k in range(1, d - 1)), default=float("inf"))
            cells.append(f"{best:13.4f}")
        best20 = min((unit_cost_cancel(d, k, 0.2) for k in range(1, d - 1)), default=float("inf"))
        save = (hold - min(best20, hold)) * 18 if hold != float("inf") else float("nan")
        print(f"{T:>6} {d:>4} | {hold:12.4f} | " + " | ".join(cells) + f" | {save:6.2f}")
    print("(inf = no delivery possible: d=1 always expires in queue; cancel needs k<=d-2)")

    print("\n=== S1.d  Engine verification of the cancel optimum for other d (penalty 20%) ===")
    for d in (3, 5, 10, 20):
        c, cost, rows = trace(d)
        best = None
        for r in rows:
            if r["status"] == "ACTIVE" and r["cancel_net"] is not None and r["stock"] > 0:
                u = r["cancel_net"] / r["stock"]
                if best is None or u < best[0]:
                    best = (u, r["stock"] // QTY)
        hold_u = cost / ((c.end_tick - c.start_tick) * QTY)
        print(f" d={d:>2}: hold {hold_u:6.2f}/unit | best cancel {best[0]:6.2f}/unit after k={best[1]} deliveries "
              f"| gain {100*(hold_u-best[0])/hold_u:5.1f}%")

    print("\n=== S1.e  Cancelling a QUEUED contract ===")
    for pen in (20,):
        print(f" QUEUED refund = {java_refund(18, 10, 5, None, 15, 10, pen)} of cost 900 "
              f"(80%); after endTick -> {java_refund(18, 10, 5, None, 15, 15, pen)}")


if __name__ == "__main__":
    main()
