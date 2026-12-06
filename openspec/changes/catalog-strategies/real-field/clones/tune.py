"""Cross-entropy search for winner / climber against the four fields of fields.py.

    python -I tune.py --bot winner

Score of a game: own net worth over the mean net worth of its 20 teams (-1 without a store); a field
counts as much as any other. The result is compared with the current settings on unused games, field
by field. Writes results/tuned_<bot>.json; nothing is applied to the bot."""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
from bot.training.simulator.rival_styles import STYLES  # noqa: E402
import fields as F  # noqa: E402
from tune_real import SPACE, WINNER_ONLY, decode  # noqa: E402


def score(job):
    field, bot, seed, settings = job
    holder = {}
    original = F.play

    def keep(engine, bots):
        holder["engine"] = engine
        original(engine, bots)

    F.play = keep
    try:
        worth, rank, stores = F.game(job)
    finally:
        F.play = original
    engine = holder["engine"]
    mean = st.mean(engine.net_worth(i) for i in range(20))
    return (worth / max(1.0, mean) if stores else -1.0), worth, rank


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bot", default="winner")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--generations", type=int, default=10)
    parser.add_argument("--population", type=int, default=24)
    parser.add_argument("--games", type=int, default=8, help="per field and candidate")
    parser.add_argument("--validation", type=int, default=150, help="per field")
    args = parser.parse_args()
    cfg = STYLES[args.bot](0).cfg
    space = {**SPACE, **(WINNER_ONLY if "anchor_frac" in cfg else {})}
    mean = {n: (min(h, max(l, cfg[n])) - l) / (h - l) for n, (l, h, _) in space.items()}
    spread = {n: 0.2 for n in space}
    rng, started = random.Random(f"clones-{args.bot}"), time.time()
    with Pool(args.workers) as pool:
        def run(candidates, first, games):
            jobs = [(f, args.bot, first + i, c) for c in candidates for f in F.FIELDS for i in range(games)]
            rows = pool.map(score, jobs, chunksize=2)
            size = len(F.FIELDS) * games
            return [rows[i:i + size] for i in range(0, len(rows), size)]

        for generation in range(args.generations):
            units = [dict(mean)] + [{n: rng.gauss(mean[n], spread[n]) for n in space}
                                    for _ in range(args.population - 1)]
            results = run([decode(u, space) for u in units], 820_000 + 1000 * generation, args.games)
            means = [st.mean(r[0] for r in rows) for rows in results]
            ranked = sorted(range(len(units)), key=lambda i: -means[i])
            elite = [units[i] for i in ranked[:6]]
            for n in space:
                xs = [min(1.0, max(0.0, u[n])) for u in elite]
                mean[n], spread[n] = st.mean(xs), max(0.04, st.pstdev(xs))
            print(f"{args.bot} gen {generation + 1}/{args.generations}: best {means[ranked[0]]:.3f} "
                  f"center {means[0]:.3f} ({time.time() - started:.0f}s)", flush=True)
        tuned = decode(mean, space)
        before, after = run([{}, tuned], 950_000, args.validation)
    report = {"bot": args.bot, "tuned_settings": tuned, "fields": {}}
    for k, field in enumerate(F.FIELDS):
        part = slice(k * args.validation, (k + 1) * args.validation)
        diff = [a[0] - b[0] for a, b in zip(after[part], before[part])]
        report["fields"][field] = {
            "score_diff": round(st.mean(diff), 3), "ci95": round(1.96 * st.stdev(diff) / math.sqrt(len(diff)), 3),
            **{f"{label}_{key}": round(st.mean(r[i] for r in rows[part]), 1)
               for label, rows in (("old", before), ("new", after)) for i, key in ((1, "net"), (2, "rank"))}}
    diff = [a[0] - b[0] for a, b in zip(after, before)]
    low, half = st.mean(diff), 1.96 * st.stdev(diff) / math.sqrt(len(diff))
    report.update(score_diff=round(low, 3), ci95=round(half, 3), better=low - half > 0)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / f"tuned_{args.bot}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
