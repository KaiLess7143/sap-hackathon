"""Champion experiments: probe (champion vs fields), ablation, parametric ticks.

Run from research/strategy/scripts:
  source "<repo>/bot/training/.venv/bin/activate"
  python -m champion.run_ablation --exp probe --games 100 --sizes 8,16,24 --jobs 9
  python -m champion.run_ablation --exp ablation --games 100 --sizes 8,16,24 --jobs 9 --json abl.json
  python -m champion.run_ablation --exp ablation --ticks 100 --fields mixed,copy_mixed --sizes 8,16
  python -m champion.run_ablation --one champ,adaptive_snipe_sa,llm,naive_default,overbid,value,bigzone,sniper

Every probe takes ONE seat in a fixed background; the same seeds are used for
all probes of a cell (common random numbers) and the probe always sits in the
same (shuffled) seat, so differences are paired: CI = mean(delta) +- 1.96 sd/sqrt(n).
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from tournament.harness import default_map
from tournament.run_tournament import MIXES as BASE_MIXES, expand

from .champ import VARIANTS, ChampGame, make

MIXES = dict(BASE_MIXES)
# copycat fields: several rivals run the full champion
MIXES["copy_mixed"] = dict({k: v * 0.7 for k, v in BASE_MIXES["mixed"].items()}, champ=0.3)
MIXES["copy_sharks"] = dict({k: v * 0.5 for k, v in BASE_MIXES["sharks"].items()}, champ=0.5)
MIXES["copy_all"] = {"champ": 1.0}

PROBES = ["champ", "champ_v1", "adaptive_snipe_sa", "adaptive_snipe", "value", "monopoly", "sniper", "value_aggr"]


def play(args):
    bg, probe, seed, ticks, rules_kw, copy_self = args
    if copy_self and probe in VARIANTS:
        bg = [probe if lab == "champ" else lab for lab in bg]   # copycats run the probe's own variant
    from bot.training.simulator.rules import GameRules
    rng = random.Random(seed)
    labels = list(bg) + ["__PROBE__"]
    rng.shuffle(labels)
    strats = [(probe if lab == "__PROBE__" else lab, make(probe if lab == "__PROBE__" else lab)) for lab in labels]
    rules = GameRules(**rules_kw) if rules_kw else None
    g = ChampGame(default_map(), strats, seed=seed, playing_ticks=ticks, rules=rules)
    res = g.play()
    pi = labels.index("__PROBE__")
    p = res[pi]
    champs = [r.net_worth for i, r in enumerate(res) if r.label in ("champ", probe) and i != pi]
    return dict(seed=seed, nw=p.net_worth, rank=p.rank, dnq=p.classification == "DNQ", paid=p.paid,
                stores=len(p.stores), cancels=p.cancels, contracts=p.contracts, n=len(res),
                best_other=max(r.net_worth for i, r in enumerate(res) if i != pi),
                champ_bg=statistics.mean(champs) if champs else None,
                champ_bg_dnq=(sum(1 for i, r in enumerate(res) if r.label in ("champ", probe) and i != pi
                                  and r.classification == "DNQ") / len(champs)) if champs else None)


def run_jobs(jobs, n):
    if n <= 1:
        return [play(a) for a in jobs]
    with ProcessPoolExecutor(max_workers=n) as ex:
        return list(ex.map(play, jobs, chunksize=4))


def ci(xs):
    if len(xs) < 2:
        return 0.0
    return 1.96 * statistics.stdev(xs) / math.sqrt(len(xs))


def summarize(rows):
    nw = [r["nw"] for r in rows]
    rk = [r["rank"] for r in rows]
    return dict(n=len(rows), nw=statistics.mean(nw), nw_ci=ci(nw), rank=statistics.mean(rk), rank_ci=ci(rk),
                win=100 * sum(r["rank"] == 1 for r in rows) / len(rows),
                dnq=100 * sum(r["dnq"] for r in rows) / len(rows),
                paid=statistics.mean(r["paid"] for r in rows), stores=statistics.mean(r["stores"] for r in rows),
                copy_dnq=("-" if rows[0].get("champ_bg_dnq") is None else
                          f"{100 * statistics.mean(r['champ_bg_dnq'] for r in rows):.0f}"))


def paired(rows, ref):
    by = {r["seed"]: r for r in ref}
    dn = [r["nw"] - by[r["seed"]]["nw"] for r in rows if r["seed"] in by]
    dr = [r["rank"] - by[r["seed"]]["rank"] for r in rows if r["seed"] in by]
    return statistics.mean(dn), ci(dn), statistics.mean(dr), ci(dr)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=["probe", "ablation"], default="ablation")
    ap.add_argument("--games", type=int, default=100)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--ticks", type=int, default=50)
    ap.add_argument("--sizes", default="8,16,24")
    ap.add_argument("--fields", default="naive_heavy,mixed,sharks,copy_mixed,copy_sharks")
    ap.add_argument("--variants", help="comma list (default: all VARIANTS / PROBES)")
    ap.add_argument("--jobs", type=int, default=9)
    ap.add_argument("--json")
    ap.add_argument("--one", help="comma list of labels: one verbose game")
    ap.add_argument("--zone-parallel", action="store_true")
    ap.add_argument("--copy-self", action="store_true", help="copycat seats run the probe's variant (self-play)")
    a = ap.parse_args(argv)
    rules_kw = {"auction_strategy": "ZONE_PARALLEL"} if a.zone_parallel else {}

    if a.one:
        labels = a.one.split(",")
        strats = [(lab, make(lab)) for lab in labels]
        g = ChampGame(default_map(), strats, seed=a.seed, playing_ticks=a.ticks)
        for r in sorted(g.play(), key=lambda r: r.rank):
            print(f"#{r.rank} {r.label:<20} NW={r.net_worth:>9,} cls={r.classification} stores={r.stores} "
                  f"paid={r.paid:,} rev={r.revenue:,} contracts={r.contracts} cancels={r.cancels} "
                  f"cancel_loss={r.cancel_loss:,}")
        return

    probes = a.variants.split(",") if a.variants else (PROBES if a.exp == "probe" else list(VARIANTS))
    if "champ" not in probes:
        probes = ["champ"] + probes
    sizes = [int(x) for x in a.sizes.split(",")]
    fields = a.fields.split(",")
    t0 = time.time()
    raw = {}
    md = []
    for n in sizes:
        for f in fields:
            bg = expand(MIXES[f], n - 1)
            jobs, keys = [], []
            for p in probes:
                for i in range(a.games):
                    jobs.append((bg, p, a.seed + i, a.ticks, rules_kw, a.copy_self))
                    keys.append(p)
            out = run_jobs(jobs, a.jobs)
            cell = {p: [] for p in probes}
            for k, r in zip(keys, out):
                cell[k].append(r)
            raw[f"{f}:{n}"] = cell
            ref = cell["champ"]
            lines = [f"\n### {f}, {n} echipe, T={a.ticks} ({a.games} jocuri/probe)\n",
                     "| probe | NW mediu ± CI | rank ± CI | win % | DNQ % | plătit | magazine | ΔNW vs champ ± CI | Δrank ± CI | DNQ % copii |",
                     "|---|---|---|---|---|---|---|---|---|---|"]
            rows = []
            for p in probes:
                s = summarize(cell[p])
                d = paired(cell[p], ref) if p != "champ" else (0, 0, 0, 0)
                rows.append((p, s, d))
            for p, s, d in rows:
                lines.append(f"| {p} | {s['nw']:,.0f} ± {s['nw_ci']:,.0f} | {s['rank']:.2f} ± {s['rank_ci']:.2f} | "
                             f"{s['win']:.0f} | {s['dnq']:.0f} | {s['paid']:,.0f} | {s['stores']:.2f} | "
                             f"{d[0]:+,.0f} ± {d[1]:,.0f} | {d[2]:+.2f} ± {d[3]:.2f} | {s['copy_dnq']} |")
            md.append("\n".join(lines))
            print(md[-1], flush=True)
    print(f"\n_{sum(len(v) for c in raw.values() for v in c.values())} jocuri, {time.time() - t0:.0f}s_")
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(dict(args=vars(a), raw=raw), fh)


if __name__ == "__main__":
    sys.exit(main())
