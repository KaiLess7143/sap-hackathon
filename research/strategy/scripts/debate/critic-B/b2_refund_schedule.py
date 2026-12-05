"""Critic B / test 3: refund-cycle schedules in the validated engine.

One store (Ginger, shelf 440), price 1,000,000 (nothing sells) so stock deltas = deliveries.
Supplier Sandfire (18), q=100/tick, d=5, T=50, penalty 20%.
Schedules:
  HOLD        : next contract submitted at c+d-1 (old: deliveries c+2..c+d)
  CANCEL-OVL  : submit next at c+d-2, cancel old after tick c+d-1 (overlap: 2q capacity for 1 tick)
  CANCEL-SEQ  : cancel old after tick c+d-1 and submit the replacement in the same window
               (no extra capacity, but one tick without delivery per cycle)
Then queue-farming: a contract deliberately queued w ticks (blocker owns the capacity),
cancelled at endTick-1.  Cost per delivered unit, x list price.
Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply" python b2_refund_schedule.py
"""
import sys
sys.path.insert(0, "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/supply")
from common import make_engine, store_index, GameRules

T, D, Q, SUP = 50, 5, 100, 1


def run(schedule):
    eng = make_engine(playing_ticks=T, n_teams=1, owners={}, starting_balance=10**8)
    gm = eng.map
    sid = store_index(gm, "Ginger Salt Shop")
    eng.store_owner[sid] = 0; eng.teams[0].owned_stores.add(sid)
    eng.set_price(0, sid, 1_000_000)
    bal0 = eng.teams[0].balance
    deliveries, maxcap = [], 0
    live = []  # contract ids in order
    next_submit = 0
    while eng.phase == "PLAYING":
        c = eng.tick
        # cancel step
        if schedule.startswith("CANCEL"):
            for cid in list(live):
                k = eng.teams[0].contracts[cid]
                if k.status == "ACTIVE" and k.end_tick - 1 == c:
                    eng.cancel_contract(0, cid)
        if c == next_submit and c + 2 <= T:
            dur = min(D, T - c + 1) if schedule == "HOLD" else min(D, max(2, T - c + 1))
            cid = eng.sign_contract(0, sid, SUP, Q, 18, dur)
            live.append(cid)
            if schedule == "HOLD":
                next_submit = c + dur - 1
            elif schedule == "CANCEL-OVL":
                next_submit = c + dur - 2
            else:  # CANCEL-SEQ
                next_submit = c + dur - 1
        before = eng.store_stock[sid]
        eng.step_tick()
        maxcap = max(maxcap, eng.supplier_used_capacity[SUP])
        deliveries.append(eng.store_stock[sid] - before)
        eng.store_stock[sid] = 0  # emulate selling everything (keeps the shelf from capping deliveries)
    nw = eng.net_worth(0)
    spent_net = bal0 - nw  # net cash out incl. value of contracts still live at the end
    units = sum(deliveries)
    gaps = [t + 1 for t, x in enumerate(deliveries) if x == 0 and t + 1 >= 2]
    return spent_net / units / 18, units, gaps, maxcap


def queue_farm(w):
    """blocker (team 1) holds all Sandfire capacity for w ticks; our contract waits w ticks."""
    eng = make_engine(playing_ticks=50, n_teams=2, owners={}, starting_balance=10**8)
    sid = store_index(eng.map, "Ginger Salt Shop"); sid2 = store_index(eng.map, "Sandfire Exchange")
    for s, t in ((sid, 0), (sid2, 1)):
        eng.store_owner[s] = t; eng.teams[t].owned_stores.add(s); eng.set_price(t, s, 1_000_000)
    cap = eng.map.suppliers[SUP].capacity_per_tick
    if w > 0:
        b = eng.sign_contract(1, sid2, SUP, cap, 18, 5)  # activates tick 1
    eng.step_tick() if w > 0 else None                     # now tick 1, blocker ACTIVE
    bal0 = eng.teams[0].balance
    me = eng.sign_contract(0, sid, SUP, Q, 18, D)
    sub = eng.tick
    delivered = 0
    while eng.phase == "PLAYING":
        c = eng.tick
        if w > 0 and c == sub + w - 1 + 0 and eng.teams[1].contracts[b].status == "ACTIVE":
            eng.cancel_contract(1, b)                      # frees capacity -> we activate at tick sub+w
        k = eng.teams[0].contracts[me]
        if k.status == "ACTIVE" and k.end_tick - 1 == c:
            eng.cancel_contract(0, me)
            break
        before = eng.store_stock[sid]
        eng.step_tick()
        delivered += eng.store_stock[sid] - before
        eng.store_stock[sid] = 0
    k = eng.teams[0].contracts[me]
    net = bal0 - eng.teams[0].balance
    return k.start_tick - sub - 1, delivered, net, net / max(delivered, 1) / 18


if __name__ == "__main__":
    print("schedule     cost/unit(x list)  units delivered  ticks w/o delivery            max Sandfire used")
    for s in ("HOLD", "CANCEL-OVL", "CANCEL-SEQ"):
        cu, u, g, mc = run(s)
        print(f"{s:<12} {cu:>8.3f}          {u:>6}          {str(g)[:40]:<40} {mc}")
    print("\nqueue farming (d=5, cancel at endTick-1): queue ticks, units delivered, net cost, cost/unit (x list)")
    for w in (0, 1, 2):
        print("  w=%d -> %s" % (w, queue_farm(w)))
