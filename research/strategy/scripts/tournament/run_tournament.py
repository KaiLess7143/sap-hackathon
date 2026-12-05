"""Run many full games and rank strategies.

Usage (from research/strategy/scripts):
  source "<repo>/bot/training/.venv/bin/activate"
  python -m tournament.run_tournament --suite all --games 40 --jobs 8
  python -m tournament.run_tournament --field value,naive_default,llm,llm,overbid,naive_dur5,sniper,monopoly --games 50
  python -m tournament.run_tournament --one value,llm,naive_default,overbid --seed 3   # verbose single game

Each game: fresh seed -> random auction order, random latencies, random
seat order. Output: mean/std net worth, mean rank, win %, DNQ %, mean paid
for stores, per strategy label (aggregated over all seats with that label).
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from .harness import Game, default_map
from .strategies import REGISTRY

# Field mixes as proportions; expanded to N-1 background seats (the probe
# takes the last seat) by largest remainder.
MIXES = {
    # many teams start from the playbot and barely change it
    "naive_heavy": {"naive_default": .30, "naive_dur5": .15, "naive_tuned": .15, "naive_retry": .15,
                    "naive_retry_rich": .10, "llm": .15},
    # plausible hackathon field
    "mixed": {"naive_default": .15, "naive_dur5": .10, "naive_retry": .10, "llm": .30, "overbid": .10,
              "value_nopatience": .15, "bigzone": .10},
    # strong field
    "sharks": {"value": .20, "value_nopatience": .15, "sniper": .15, "monopoly": .15, "bigzone": .15,
               "overbid": .10, "llm": .10},
}
PROBES = ["adaptive", "adaptive_inc", "adaptive_snipe", "adaptive_snipe_sa", "value", "value_nopatience", "value_aggr", "value_cheap", "value_slow", "sniper", "monopoly",
          "bigzone", "overbid", "llm", "naive_retry", "naive_tuned", "naive_default"]
FFA = ["adaptive_snipe", "value", "value_nopatience", "sniper", "monopoly", "bigzone", "overbid", "llm", "naive_retry"]


def expand(mix: dict, seats: int) -> list[str]:
    raw = {k: v * seats / sum(mix.values()) for k, v in mix.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: -(raw[k] - out[k]))[: seats - sum(out.values())]:
        out[k] += 1
    return [k for k, n in out.items() for _ in range(n)]


def play_one(args):
    labels, seed, ticks, rules_kw = args
    from bot.training.simulator.rules import GameRules
    rng = random.Random(seed)
    labels = list(labels)
    rng.shuffle(labels)
    strats = [(lab, REGISTRY[lab]()) for lab in labels]
    rules = GameRules(**rules_kw) if rules_kw else None
    g = Game(default_map(), strats, seed=seed, playing_ticks=ticks, rules=rules)
    res = g.play()
    return [r.__dict__ for r in res]


def aggregate(results, focus=None):
    agg = defaultdict(lambda: dict(nw=[], rank=[], win=0, dnq=0, paid=[], stores=[], n=0))
    for game in results:
        for r in game:
            a = agg[r["label"]]
            a["n"] += 1
            a["nw"].append(r["net_worth"])
            a["rank"].append(r["rank"])
            a["win"] += r["rank"] == 1
            a["dnq"] += r["classification"] == "DNQ"
            a["paid"].append(r["paid"])
            a["stores"].append(len(r["stores"]))
    rows = []
    for lab, a in agg.items():
        if focus and lab not in focus:
            continue
        rows.append(dict(label=lab, n=a["n"], mean=statistics.mean(a["nw"]),
                         std=statistics.pstdev(a["nw"]) if len(a["nw"]) > 1 else 0.0,
                         rank=statistics.mean(a["rank"]), win=100 * a["win"] / a["n"],
                         dnq=100 * a["dnq"] / a["n"], paid=statistics.mean(a["paid"]),
                         stores=statistics.mean(a["stores"])))
    rows.sort(key=lambda r: -r["mean"])
    return rows


def table(rows, title):
    out = [f"\n### {title}\n",
           "| # | strategy | games | mean NW | std | mean rank | win % | DNQ % | paid for stores | stores |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        out.append(f"| {i} | {r['label']} | {r['n']} | {r['mean']:,.0f} | {r['std']:,.0f} | {r['rank']:.2f} | "
                   f"{r['win']:.0f} | {r['dnq']:.0f} | {r['paid']:,.0f} | {r['stores']:.2f} |")
    return "\n".join(out)


def run_jobs(jobs_args, jobs):
    if jobs <= 1:
        return [play_one(a) for a in jobs_args]
    with ProcessPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(play_one, jobs_args, chunksize=2))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=["all", "probe", "ffa", "fields"], default=None)
    ap.add_argument("--field", help="comma list of strategy names (one game = these seats)")
    ap.add_argument("--one", help="comma list: play ONE game verbosely")
    ap.add_argument("--games", type=int, default=30)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--ticks", type=int, default=50)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--sizes", default="8", help="team counts for suites, e.g. 8,16,24")
    ap.add_argument("--zone-parallel", action="store_true")
    ap.add_argument("--json", help="write raw results here")
    ap.add_argument("--probes", help="comma list overriding the PROBES list")
    a = ap.parse_args(argv)
    rules_kw = {"auction_strategy": "ZONE_PARALLEL"} if a.zone_parallel else {}
    global PROBES
    if a.probes:
        PROBES = a.probes.split(",")
    t0 = time.time()
    all_raw = {}
    md = []

    if a.one:
        labels = a.one.split(",")
        res = play_one((labels, a.seed, a.ticks, rules_kw))
        for r in sorted(res, key=lambda r: r["rank"]):
            print(f"#{r['rank']} {r['label']:<18} NW={r['net_worth']:>8,} cls={r['classification']} "
                  f"stores={r['stores']} paid={r['paid']:,} rev={r['revenue']:,} contracts={r['contracts']} "
                  f"cancels={r['cancels']} cancel_loss={r['cancel_loss']:,} lat={r['latency_ms']}")
        return

    if a.field:
        labels = a.field.split(",")
        raw = run_jobs([(labels, a.seed + i, a.ticks, rules_kw) for i in range(a.games)], a.jobs)
        md.append(table(aggregate(raw), f"field {a.field} ({a.games} games)"))
        all_raw["field"] = raw

    suites = []
    if a.suite in ("all", "fields"):
        suites.append("fields")
    if a.suite in ("all", "probe"):
        suites.append("probe")
    if a.suite in ("all", "ffa"):
        suites.append("ffa")

    sizes = [int(x) for x in a.sizes.split(",")]
    if "fields" in suites:
        for n in sizes:
            for fname, mix in MIXES.items():
                bg = expand(mix, n)
                raw = run_jobs([(bg, a.seed + i, a.ticks, rules_kw) for i in range(a.games)], a.jobs)
                all_raw[f"field:{fname}:{n}"] = raw
                md.append(table(aggregate(raw), f"field '{fname}' alone, {n} teams ({a.games} games)"))

    if "probe" in suites:
        # each candidate takes one seat against the background; the SAME seeds
        # are used for every probe (common random numbers -> paired comparison)
        for n in sizes:
            for fname, mix in MIXES.items():
                bg = expand(mix, n - 1)
                probe_rows = []
                for p in PROBES:
                    raw = run_jobs([(bg + [p], a.seed + i, a.ticks, rules_kw) for i in range(a.games)], a.jobs)
                    all_raw[f"probe:{fname}:{n}:{p}"] = raw
                    rows = []
                    for game in raw:
                        seat = [r for r in game if r["label"] == p]
                        rows.append([dict(r, label=p) for r in seat[-1:]])
                    probe_rows += aggregate(rows)
                probe_rows.sort(key=lambda r: -r["mean"])
                md.append(table(probe_rows, f"PROBE vs '{fname}', {n} teams ({a.games} games/probe, probe seat only)"))

    if "ffa" in suites:
        raw = run_jobs([(FFA, a.seed + 7000 + i, a.ticks, rules_kw) for i in range(a.games * 3)], a.jobs)
        # (seat order is shuffled per game inside play_one)
        all_raw["ffa"] = raw
        md.append(table(aggregate(raw), f"FREE-FOR-ALL {len(FFA)} archetypes ({a.games * 3} games)"))

    n_games = sum(len(v) for v in all_raw.values())
    md.append(f"\n_{n_games} games, {time.time() - t0:.0f}s, ticks={a.ticks}, "
              f"auction={'ZONE_PARALLEL' if a.zone_parallel else 'SEQUENTIAL'}_")
    print("\n".join(md))
    if a.json:
        with open(a.json, "w") as f:
            json.dump(all_raw, f)


if __name__ == "__main__":
    sys.exit(main())
