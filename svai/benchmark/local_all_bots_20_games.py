"""Evaluate every registered rule bot in twenty 20-player games.

Bots are assigned to a deterministic rotating roster; no policy/config parameters
are modified. Run from the repository root:
    python svai/benchmark/local_all_bots_20_games.py --workers 4
"""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing as mp
import statistics
import random
import time
from collections import defaultdict
from pathlib import Path

from bot.training import game_records
from bot.training.simulator.rival_styles import STYLES
from bot.training.tournament.common import Game, breakdown


def play_one(task: tuple) -> list[dict]:
    index, seed, ticks, out = task
    roster = sorted(STYLES)
    # 20 consecutive bots from the 29-name catalog, with coprime rotation step.
    start = (index * 20) % len(roster)
    selected = [roster[(start + i) % len(roster)] for i in range(20)]
    random.Random(seed).shuffle(selected)  # rotate seats while preserving the game roster
    specs = [f"rule:{name}" for name in selected]
    game = Game(seed, specs, playing_ticks=ticks)
    game.recorder = game_records.make(out, f"game-{index + 1:02d}-seed-{seed}",
                                      specs, seed, "rotating-all-rule-bots")
    engine = game.run()
    rows = []
    for row in breakdown(engine):
        rows.append({
            "game": index + 1,
            "seed": seed,
            "bot": selected[row["team"]],
            "team": row["team"],
            "rank": row["rank"],
            "net_worth": row["net_worth"],
            "cash": row["cash"],
            "inventory_value": row["inventory_value"],
            "contract_refund": row["contract_refund"],
            "stores": row["stores"],
            "qualified": int(row["qualified"]),
        })
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["bot"]].append(row)
    result = []
    for bot, games in grouped.items():
        worth = [r["net_worth"] for r in games]
        cash = [r["cash"] for r in games]
        result.append({
            "bot": bot,
            "games": len(games),
            "mean_net_worth": statistics.fmean(worth),
            "median_net_worth": statistics.median(worth),
            "sd_net_worth": statistics.stdev(worth) if len(worth) > 1 else 0.0,
            "mean_cash": statistics.fmean(cash),
            "median_cash": statistics.median(cash),
            "mean_inventory_value": statistics.fmean(r["inventory_value"] for r in games),
            "mean_contract_refund": statistics.fmean(r["contract_refund"] for r in games),
            "mean_rank": statistics.fmean(r["rank"] for r in games),
            "wins": sum(r["rank"] == 1 for r in games),
            "qualified_games": sum(r["qualified"] for r in games),
            "qualification_rate": statistics.fmean(r["qualified"] for r in games),
            "mean_stores": statistics.fmean(r["stores"] for r in games),
        })
    return sorted(result, key=lambda r: (-r["mean_net_worth"], r["mean_rank"], r["bot"]))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def report(summary: list[dict], games: int, ticks: int, workers: int,
           elapsed: float, start_seed: int) -> str:
    lines = [
        "# Local 20-game evaluation — all registered rule bots",
        "",
        f"- Games: {games}; teams per game: 20; playing ticks: {ticks}",
        f"- Registered rule bots: {len(STYLES)}; seed range: {start_seed}–{start_seed + games - 1}",
        f"- Workers: {workers}; elapsed: {elapsed:.1f}s ({games / elapsed:.2f} games/s)",
        "- Each game uses 20 distinct bots from the full roster. The deterministic rotation gives each bot 13 or 14 games.",
        "- No bot code, strategy configuration, or parameters were changed. The rule-bot simulator is CPU-based; CUDA was available on the host but these policies do not use it.",
        "- Net worth reconciles as cash + inventory value + contract refund. Rank orders qualified teams before unqualified teams, then net worth.",
        "",
        "| Rank by mean net worth | Bot | Games | Mean net worth | Median net worth | SD net worth | Mean cash | Median cash | Mean rank | Wins | Qualified | Mean stores |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for i, row in enumerate(summary, 1):
        lines.append(
            f"| {i} | {row['bot']} | {row['games']} | {row['mean_net_worth']:,.0f} | "
            f"{row['median_net_worth']:,.0f} | {row['sd_net_worth']:,.0f} | "
            f"{row['mean_cash']:,.0f} | {row['median_cash']:,.0f} | {row['mean_rank']:.2f} | "
            f"{row['wins']} | {row['qualified_games']}/{row['games']} "
            f"({row['qualification_rate']:.0%}) | {row['mean_stores']:.2f} |"
        )
    lines.extend([
        "",
        "## Accounting note",
        "",
        "Cash is liquid balance at game end. Net worth also counts inventory and contract cancellation value. `games.csv` contains the per-game cash, inventory, refund, rank and qualification values; `summary.csv` contains per-bot aggregates.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--ticks", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", default="svai/benchmark/local-20-game-all-bots-2026-12-05")
    args = parser.parse_args()
    if args.games != 20:
        parser.error("this report is configured for exactly 20 games")
    if args.workers < 1:
        parser.error("workers must be positive")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    records = out / "records"
    records.mkdir(parents=True, exist_ok=True)
    tasks = [(i, args.seed + i, args.ticks, str(records)) for i in range(args.games)]
    start = time.monotonic()
    if args.workers == 1:
        result_sets = [play_one(task) for task in tasks]
    else:
        with mp.get_context("spawn").Pool(args.workers) as pool:
            result_sets = pool.map(play_one, tasks, chunksize=1)
    elapsed = time.monotonic() - start
    rows = [row for result in result_sets for row in result]
    summary = summarize(rows)
    write_csv(out / "games.csv", rows)
    write_csv(out / "summary.csv", summary)
    (out / "report.md").write_text(
        report(summary, args.games, args.ticks, args.workers, elapsed, args.seed), encoding="utf-8")
    (out / "run.json").write_text(json.dumps({
        "games": args.games, "ticks": args.ticks, "seed": args.seed,
        "workers": args.workers, "elapsed_seconds": elapsed,
        "bots": sorted(STYLES),
    }, indent=2), encoding="utf-8")
    print(f"completed {args.games} games / {len(STYLES)} bots in {elapsed:.1f}s -> {out}", flush=True)


if __name__ == "__main__":
    main()
