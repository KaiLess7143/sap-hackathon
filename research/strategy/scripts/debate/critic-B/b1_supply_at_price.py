"""Critic B / test 1+2: re-run doc 03's S4 supply comparisons at the profit-optimal
price (~44) instead of 33, and under different rival supplier-choice models.

Reuses doc 03's Agent/Policy unchanged (imported read-only); only the module-level
PRICE and the rivals' supplier ordering are varied.

Rival models:
  ladder  : doc 03 baseline -- every rival picks the cheapest supplier with visible
            free capacity (herds onto Sandfire 18 / Mirage 19 at the same tick)
  idorder : rivals try suppliers in id order (what the Go playbot does: Amber 23 first)
  random  : rivals use a random supplier order per contract

Run:
  source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
  cd "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/debate/critic-B"
  PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply" python b1_supply_at_price.py [--quick]
"""
from __future__ import annotations

import argparse
import math
import random
import statistics
import sys
from dataclasses import replace

sys.path.insert(0, "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/supply")
import s4_policy_sim as s4  # noqa: E402
from common import make_engine, max_duration, load_map, GameRules  # noqa: E402

RIVAL_ORDER = "ladder"


class OrderedAgent(s4.Agent):
    """Same as s4.Agent but the supplier scan order is configurable."""

    def __init__(self, tid, pol, rng, order="ladder"):
        super().__init__(tid, pol, rng)
        self.order = order

    def act(self, eng, pending_used):
        if self.order == "ladder":
            return super().act(eng, pending_used)
        s4.contested(eng)  # populate the cache with the true price ladder before patching `sorted`
        sups = list(eng.map.suppliers)
        if self.order == "idorder":
            key = sorted(sups, key=lambda s: s.id)
        elif self.order.startswith("safe"):  # cheap 18/19 only while visible free capacity >= SAFE_FREE
            thr = int(self.order[4:] or 300)
            key = sorted([s for s in sups if s.price_per_unit >= 22
                          or s.capacity_per_tick - eng.supplier_used_capacity[s.id] >= thr],
                         key=lambda s: (s.price_per_unit, s.id))
        elif self.order == "nocheap":  # never touch the contested 18/19 suppliers
            key = sorted([s for s in sups if s.price_per_unit >= 22], key=lambda s: (s.price_per_unit, s.id))
        else:
            key = sups[:]
            self.rng.shuffle(key)
        orig = s4.sorted if hasattr(s4, "sorted") else None
        # temporarily replace the builtin `sorted` seen by s4.Agent.act for the supplier scan
        import builtins
        real_sorted = builtins.sorted

        def fake_sorted(it, key=None, reverse=False):
            lst = list(it)
            if lst and hasattr(lst[0], "capacity_per_tick"):
                return list(key_list)
            return real_sorted(lst, key=key, reverse=reverse)
        key_list = key
        s4.sorted = fake_sorted
        try:
            return super().act(eng, pending_used)
        finally:
            if orig is None:
                del s4.sorted
            else:
                s4.sorted = orig


def play(me, rival, rotation, playing_ticks=50, seed=0, rival_order="ladder", penalty=20, my_order="ladder"):
    gm = load_map()
    owners = s4.owners_for(rotation, gm)
    eng = make_engine(playing_ticks=playing_ticks, owners=owners, starting_balance=100_000,
                      rules=GameRules(contract_cancel_penalty_percent=penalty))
    for sid, t in owners.items():
        eng.set_price(t, sid, s4.PRICE)
    rng = random.Random(seed)
    agents = [OrderedAgent(0, me, rng, my_order)] + [OrderedAgent(t, rival, rng, rival_order) for t in range(1, 8)]
    sold = 0
    while eng.phase == "PLAYING":
        order = agents[:]
        rng.shuffle(order)
        for a in order:
            a.act(eng, [0] * len(eng.map.suppliers))
        r0 = eng.teams[0].total_revenue
        eng.step_tick()
        sold += (eng.teams[0].total_revenue - r0) // s4.PRICE
    return eng.net_worth(0), sold


SEEDS = (0, 1, 2)


def compare(me, rival, rival_order="ladder", **kw):
    d, nws, solds = [], [], []
    for seed in SEEDS:
        for rot in range(8):
            base, _ = play(rival, rival, rot, seed=seed, rival_order=rival_order,
                           **{k: v for k, v in kw.items() if k != "my_order"})
            nw, sold = play(me, rival, rot, seed=seed, rival_order=rival_order, **kw)
            d.append(nw - base)
            nws.append(nw)
            solds.append(sold)
    return statistics.mean(d), min(d), statistics.mean(nws), statistics.mean(solds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    global SEEDS
    if a.quick:
        SEEDS = (0,)
    B = s4.Policy()
    HOLD_SP1 = replace(B, split=True, premium=1)
    CAN_SP = replace(B, mode="cancel", split=True)
    CAN_SP1 = replace(B, mode="cancel", split=True, premium=1)
    tests = [
        ("HOLD+split+prem1        vs baseline", HOLD_SP1, B),
        ("CANCEL+split            vs baseline", CAN_SP, B),
        ("CANCEL+split+prem1      vs baseline", CAN_SP1, B),
        # isolate the refund cycle in a world where rivals also play split+premium1 hold
        ("CANCEL+split+prem1      vs HOLD+split+prem1 rivals", CAN_SP1, HOLD_SP1),
        # isolate the premium when rivals are already smart cancel+split
        ("CANCEL+split+prem1      vs CANCEL+split rivals", CAN_SP1, CAN_SP),
        ("CANCEL+split+prem2      vs CANCEL+split+prem1 rivals", replace(CAN_SP1, premium=2), CAN_SP1),
        ("HOLD+split+prem1        vs CANCEL+split+prem1 rivals", HOLD_SP1, CAN_SP1),
    ]
    for price in (33, 44):
        s4.PRICE = price
        for order in ("ladder", "idorder", "random"):
            print(f"\n#### price {price} (everyone), rivals' supplier order = {order}")
            for name, me, rv in tests:
                if order != "ladder" and "rivals" in name:
                    continue
                m, mn, nw, sold = compare(me, rv, rival_order=order)
                print(f"{name:<52} dNW {m:>+9.0f} (min {mn:>+8.0f})  NW {nw:>9.0f}  sold {sold:>6.0f}")
            if order == "ladder":
                for nm, pol in (("CANCEL+split, avoid 18/19 (nocheap)", CAN_SP), ("HOLD, avoid 18/19 (nocheap)", B)):
                    m, mn, nw, sold = compare(pol, B, rival_order=order, my_order="nocheap")
                    print(f"{nm:<52} dNW {m:>+9.0f} (min {mn:>+8.0f})  NW {nw:>9.0f}  sold {sold:>6.0f}")
            # absolute: what the baseline itself earns (NW) at this price
            _, _, nw, sold = compare(B, B, rival_order=order)
            print(f"{'(baseline vs baseline: absolute NW)':<52} {'':>27} NW {nw:>9.0f}  sold {sold:>6.0f}")


if __name__ == "__main__":
    main()
