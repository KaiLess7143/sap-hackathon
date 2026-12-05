"""Checks that the sim (sim-ref Engine, used by the harness) models the contract
mechanics doc 04 verified on the real server. Prints PASS/FAIL per item.

  python -m champion.verify_mechanics
"""
from __future__ import annotations

import random

from tournament.harness import default_map
from bot.training.simulator.engine import Engine


def eng(owners):
    e = Engine(default_map(), [0, 1], playing_ticks=50, rng=random.Random(0))
    e.phase = "PLAYING"
    for sid, t in owners.items():
        e.store_owner[sid] = t
        e.teams[t].owned_stores.add(sid)
    for sid in owners:
        e.store_price[sid] = 66          # sells nothing -> stock = deliveries exactly
    return e


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


def main():
    gm = default_map()
    sup = min(range(len(gm.suppliers)), key=lambda i: gm.suppliers[i].price_per_unit)
    lp = gm.suppliers[sup].price_per_unit

    # 1. activation lag + D-1 deliveries: signed at tick 0, D=5 -> deliveries at ticks 2..5
    e = eng({0: 0})
    e.sign_contract(0, 0, sup, 7, lp, 5)
    hist = []
    for _ in range(7):
        e.step_tick()
        hist.append(e.store_stock[0])
    check("activation lag (first delivery at tick 2)", hist[0] == 0 and hist[1] == 7, str(hist))
    check("D-1 deliveries (D=5 -> 4)", hist[-1] == 28, str(hist))

    # 2. refund over-count: 3x22 D5 signed at 0, start 1, cancel after tick 4 -> 0.8*2*66 = 106 (floor penalty)
    e = eng({0: 0})
    s22 = [i for i, s in enumerate(gm.suppliers) if s.price_per_unit <= 22][0]
    cid = e.sign_contract(0, 0, s22, 3, 22, 5)
    for _ in range(4):
        e.step_tick()
    r = e.cancel_contract(0, cid)
    check("refund over-count (doc 04 H1a: 106)", r == 106, f"refund={r}, deliveries={e.store_stock[0] // 3}")

    # 3. queue FIFO at equal offered price: two contracts that do not both fit
    e = eng({0: 0, 1: 1})
    cap = gm.suppliers[sup].capacity_per_tick
    q = cap // 2 + 1
    a = e.sign_contract(0, 0, sup, q, lp, 5)
    b = e.sign_contract(1, 1, sup, q, lp, 5)
    e.step_tick()
    st = (e.teams[0].contracts[a].status, e.teams[1].contracts[b].status)
    check("queue FIFO for equal offers (lower id first)", st == ("ACTIVE", "QUEUED"), str(st))
    e = eng({0: 0, 1: 1})
    a = e.sign_contract(0, 0, sup, q, lp, 5)
    b = e.sign_contract(1, 1, sup, q, lp + 1, 5)
    e.step_tick()
    st = (e.teams[0].contracts[a].status, e.teams[1].contracts[b].status)
    check("queue priority: higher offer jumps the queue", st == ("QUEUED", "ACTIVE"), str(st))

    # 4. shelf overflow: deliveries capped at shelf capacity (excess lost)
    e = eng({0: 0})
    shelf = gm.stores[0].shelf_capacity
    big = min(cap, shelf)
    e.sign_contract(0, 0, sup, big, lp, 5)
    e.sign_contract(0, 0, [i for i in range(len(gm.suppliers)) if i != sup][0], 100, 30, 5)
    for _ in range(3):
        e.step_tick()
    check("shelf overflow capped", e.store_stock[0] == shelf, f"stock={e.store_stock[0]} shelf={shelf}")

    # 5. renewal on the same supplier needs 2q for one tick (activation before expiry)
    e = eng({0: 0})
    q = int(cap * 0.6)
    c1 = e.sign_contract(0, 0, sup, q, lp, 5)        # ACTIVE ticks 1..5
    for _ in range(3):
        e.step_tick()                                 # now tick 3
    c2 = e.sign_contract(0, 0, sup, q, lp, 5)        # would activate at tick 4 while c1 still ACTIVE
    e.step_tick()
    check("renewal needs 2q capacity (same supplier)", e.teams[0].contracts[c2].status == "QUEUED",
          e.teams[0].contracts[c2].status)
    # 6. cancel frees capacity immediately
    e.cancel_contract(0, c1)
    e.step_tick()
    check("cancel frees capacity immediately", e.teams[0].contracts[c2].status == "ACTIVE",
          e.teams[0].contracts[c2].status)
    print("NOT MODELLED by sim: submit-order within a tick across teams (harness shuffles; ChampGame adds "
          "`fast` ordering), SSE auction latency is a model (30-150 ms), D=1 never delivers (implied by lag).")


if __name__ == "__main__":
    main()
