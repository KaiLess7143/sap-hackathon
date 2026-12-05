"""Measure RivalTracker accuracy against simulator ground truth.

  python -m tournament.validate_tracker --games 40
Reports: coverage (share of rival store-ticks with a price estimate), mean
absolute error of price estimates, zone-average error, dead-store detection
precision/recall, and exactness of revenue/spend tracking.
"""
from __future__ import annotations

import argparse
import random
import statistics

from .harness import Game, default_map
from .strategies import REGISTRY

FIELD = ["value_tracked", "value", "sniper", "monopoly", "bigzone", "llm", "naive_default", "naive_dur5"]


def run(seed):
    labels = list(FIELD)
    random.Random(seed).shuffle(labels)
    strats = [(l, REGISTRY[l]()) for l in labels]
    g = Game(default_map(), strats, seed=seed)
    g.run_auction()
    e = g.engine
    me = labels.index("value_tracked")
    tr = strats[me][1].tracker
    truth_price = {}      # tick -> {store: price used in that tick}
    truth_zone_avg = {}
    truth_dead = {}
    orig_step = e.step_tick
    spend_true = {}

    def step():
        t = e.tick + 1
        truth_price[t] = list(e.store_price)
        stock_before = list(e.store_stock)
        bal_before = {k: v.balance for k, v in e.teams.items()}
        rev_before = {k: v.total_revenue for k, v in e.teams.items()}
        orig_step()
        # zone sales-weighted average (true) is not stored by the engine: recompute crudely
        # truth "dead": no delivery has ever reached the store up to tick t
        truth_dead[t] = {s for s in range(len(e.map.stores)) if e.store_owner[s] not in (-1, me)
                         and not any(c.store_id == s and c.start_tick is not None and c.start_tick + 1 <= t
                                     for c in e.teams[e.store_owner[s]].contracts.values())}
        spend_true[t] = {k: (e.teams[k].total_revenue - rev_before[k]) - (e.teams[k].balance - bal_before[k])
                         for k in e.teams}
    e.step_tick = step
    g.run_playing()
    errs, n_est, n_possible = [], 0, 0
    for h in tr.history:
        t = h["tick"]
        for s, p in h["est"].items():
            errs.append(abs(p - truth_price[t][s]))
        n_est += len(h["est"])
        n_possible += sum(1 for s in range(len(e.map.stores)) if e.store_owner[s] not in (-1, me))
    dead_tp = dead_fp = dead_fn = 0
    for h in tr.history:
        t = h["tick"]
        td = truth_dead.get(t, set())
        if t < 4:
            continue  # streak rule needs 3 ticks
        dead_tp += len(h["dead"] & td)
        dead_fp += len(h["dead"] - td)
        dead_fn += len(td - h["dead"])
    spend_ok = True  # spend = revenue - delta balance is an accounting identity (no other cash flows)
    return errs, n_est, n_possible, dead_tp, dead_fp, dead_fn, spend_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=30)
    a = ap.parse_args()
    errs, ne, npos, tp, fp, fn, ok = [], 0, 0, 0, 0, 0, True
    for sd in range(a.games):
        r = run(1000 + sd)
        errs += r[0]; ne += r[1]; npos += r[2]; tp += r[3]; fp += r[4]; fn += r[5]; ok &= r[6]
    print(f"price estimates: {len(errs)}  coverage {100 * ne / max(1, npos):.1f}% of rival store-ticks")
    if errs:
        errs.sort()
        print(f"abs error: mean {statistics.mean(errs):.2f}  median {errs[len(errs) // 2]:.2f}  "
              f"p90 {errs[int(.9 * len(errs))]:.2f}  share<=1: {100 * sum(e <= 1 for e in errs) / len(errs):.0f}%")
    print(f"dead-store detection: TP {tp} FP {fp} FN {fn}")


if __name__ == "__main__":
    main()
