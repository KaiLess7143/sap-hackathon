"""Crowding study for BigZoneFighter against the previous top rule bots.

Run from the repo root:
    python svai/benchmark/bigzone_crowding_study.py --workers 4

The study runs 20 games for each lobby size (1, 5, 10, 15 BigZoneFighter copies).
It instantiates existing strategies unchanged; copies are separate team instances.
"""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing as mp
import random
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

from bot.training import game_records
from bot.training.tournament.common import Game, breakdown

SCENARIOS = (1, 5, 10, 15)
OPPONENTS = ("rival_reader", "bargain_hunter", "queue_jumper", "sniper", "monopoly_hunter")
GAMES_PER_SCENARIO = 100
TICKS = 200
START_SEED = 20261400


def build_lobby(bigzone_count: int, game_index: int, scenario_index: int) -> list[tuple[str, str, int]]:
    """Return (display label, style, clone index) for exactly 20 distinct seats."""
    labels = [(f"bigzone_fighter#{i + 1:02d}", "bigzone_fighter", i + 1)
              for i in range(bigzone_count)]
    opponent_counts = Counter()
    opponents = []
    for seat in range(20 - bigzone_count):
        style = OPPONENTS[(seat + game_index) % len(OPPONENTS)]
        opponent_counts[style] += 1
        opponents.append((f"{style}#{opponent_counts[style]:02d}", style, opponent_counts[style]))
    return labels + opponents


def play_one(task: tuple) -> list[dict]:
    scenario_index, game_index, bigzone_count, seed, records_dir = task
    lobby = build_lobby(bigzone_count, game_index, scenario_index)
    random.Random(seed).shuffle(lobby)
    specs = [f"rule:{style}" for _, style, _ in lobby]
    game = Game(seed, specs, playing_ticks=TICKS)
    rec_dir = Path(records_dir) / f"bigzone-{bigzone_count:02d}"
    game.recorder = game_records.make(rec_dir, f"game-{game_index + 1:02d}-seed-{seed}",
                                      specs, seed, f"bigzone_copies_{bigzone_count}")
    engine = game.run()
    rows = []
    for row in breakdown(engine):
        label, style, clone = lobby[row["team"]]
        rows.append({
            "scenario_bigzone_copies": bigzone_count,
            "game": game_index + 1,
            "seed": seed,
            "bot": style,
            "clone": clone,
            "label": label,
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


def vector_stats(values: list[float], device: str) -> tuple[float, float, float]:
    import torch
    tensor = torch.tensor(values, dtype=torch.float64, device=device)
    mean = float(tensor.mean().item())
    median = float(torch.quantile(tensor, 0.5).item())
    std = float(tensor.std(unbiased=True).item()) if len(values) > 1 else 0.0
    return mean, median, std


def aggregate(rows: list[dict], keys: tuple[str, ...], device: str) -> list[dict]:
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[k] for k in keys)].append(row)
    result = []
    for key, group in grouped.items():
        worth = [float(r["net_worth"]) for r in group]
        cash = [float(r["cash"]) for r in group]
        mean_worth, median_worth, sd_worth = vector_stats(worth, device)
        mean_cash, median_cash, _ = vector_stats(cash, device)
        result.append({
            **dict(zip(keys, key)),
            "seats": len(group),
            "games": len({r["game"] for r in group}),
            "mean_net_worth": mean_worth,
            "median_net_worth": median_worth,
            "sd_net_worth": sd_worth,
            "mean_cash": mean_cash,
            "median_cash": median_cash,
            "mean_rank": statistics.fmean(r["rank"] for r in group),
            "wins": sum(r["rank"] == 1 for r in group),
            "games_with_win": sum(any(r["rank"] == 1 for r in game_rows)
                                   for game_rows in _group_by_game(group).values()),
            "qualified": sum(r["qualified"] for r in group),
            "qualification_rate": statistics.fmean(r["qualified"] for r in group),
            "mean_stores": statistics.fmean(r["stores"] for r in group),
        })
    return result


def _group_by_game(rows: list[dict]) -> dict[int, list[dict]]:
    result = defaultdict(list)
    for row in rows:
        result[row["game"]].append(row)
    return result


def paired_deltas(rows: list[dict]) -> list[dict]:
    by = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["bot"] == "bigzone_fighter":
            by[row["scenario_bigzone_copies"]][row["game"]].append(row)
    base = {game: statistics.fmean(r["net_worth"] for r in values)
            for game, values in by[1].items()}
    base_rank = {game: statistics.fmean(r["rank"] for r in values)
                 for game, values in by[1].items()}
    result = []
    for count in SCENARIOS[1:]:
        diffs = [statistics.fmean(r["net_worth"] for r in by[count][game]) - base[game]
                 for game in sorted(base)]
        rank_diffs = [statistics.fmean(r["rank"] for r in by[count][game]) - base_rank[game]
                      for game in sorted(base)]
        mean = statistics.fmean(diffs)
        half = 1.96 * statistics.stdev(diffs) / (len(diffs) ** 0.5)
        rank_mean = statistics.fmean(rank_diffs)
        rank_half = 1.96 * statistics.stdev(rank_diffs) / (len(rank_diffs) ** 0.5)
        result.append({
            "bigzone_copies": count,
            "paired_games": len(diffs),
            "mean_net_worth_delta": mean,
            "net_worth_ci_low": mean - half,
            "net_worth_ci_high": mean + half,
            "mean_rank_delta": rank_mean,
            "rank_ci_low": rank_mean - rank_half,
            "rank_ci_high": rank_mean + rank_half,
        })
    return result


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def make_chart(scenario_rows: list[dict], opponent_rows: list[dict], path: Path) -> str:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return "Chart skipped: matplotlib is unavailable in this environment."
    bigzone = sorted(scenario_rows, key=lambda r: int(r["scenario_bigzone_copies"]))
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    counts = [int(r["scenario_bigzone_copies"]) for r in bigzone]
    axes[0].plot(counts, [r["mean_net_worth"] for r in bigzone], marker="o", label="BigZone mean net worth")
    axes[0].plot(counts, [r["mean_cash"] for r in bigzone], marker="s", label="BigZone mean cash")
    axes[0].set_xlabel("BigZone copies per 20-team lobby")
    axes[0].set_ylabel("Mean final value")
    axes[0].grid(alpha=0.25)
    axes[0].legend(frameon=False)
    axes[1].plot(counts, [r["mean_rank"] for r in bigzone], marker="o", color="#a33")
    axes[1].set_xlabel("BigZone copies per 20-team lobby")
    axes[1].set_ylabel("BigZone mean rank (lower is better)")
    axes[1].set_xticks(counts)
    axes[1].grid(alpha=0.25)
    fig.suptitle("BigZoneFighter under crowding pressure")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return ""


def make_report(scenario_rows: list[dict], opponent_rows: list[dict], paired: list[dict], games: int,
                workers: int, elapsed: float, start_seed: int, chart_note: str,
                stats_device: str, gpu_name: str | None) -> str:
    lines = [
        "# BigZoneFighter crowding study",
        "",
        f"- Games: {games} per scenario; {games * len(SCENARIOS)} total.",
        f"- Lobby: 20 teams; 200 playing ticks; the same {games} seeds ({start_seed}–{start_seed + games - 1}) are reused in every scenario.",
        f"- Workers: {workers}; elapsed: {elapsed:.1f}s ({games * len(SCENARIOS) / elapsed:.2f} games/s).",
        f"- CUDA: {gpu_name} used for summary mean/median/SD reductions (`{stats_device}`); game engine and rule bots remained CPU-only.",
        "- Strategies/parameters are unchanged. Copies are independent bot instances with the same rule configuration.",
        "- Every scenario includes BigZoneFighter plus the previous top non-BigZone strategies, balanced across remaining seats: rival_reader, bargain_hunter, queue_jumper, sniper, monopoly_hunter.",
        "- This is a fixed-parameter crowding evaluation, not training. Net worth = cash + inventory value + contract refund.",
        "",
        "## BigZoneFighter by crowding level",
        "",
        "| BigZone copies | Games | BigZone seats | Mean net worth | Median net worth | SD net worth | Mean cash | Mean rank | Seat wins | Games with a BigZone win | Qualified | Mean stores |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in sorted(scenario_rows, key=lambda x: int(x["scenario_bigzone_copies"])):
        lines.append(
            f"| {r['scenario_bigzone_copies']} | {games} | {r['seats']} | {r['mean_net_worth']:,.0f} | "
            f"{r['median_net_worth']:,.0f} | {r['sd_net_worth']:,.0f} | {r['mean_cash']:,.0f} | "
            f"{r['mean_rank']:.2f} | {r['wins']} | {r['games_with_win']} | {r['qualified']}/{r['seats']} "
            f"({r['qualification_rate']:.0%}) | {r['mean_stores']:.2f} |"
        )
    lines += ["", "## Paired change from one BigZone copy", "",
              f"Each difference compares the per-game average of BigZone copies with the one-copy scenario on the same seed. Intervals are approximate 95% normal intervals over {games} paired games.",
              "", "| BigZone copies | Paired games | Mean net worth change | Approx. 95% interval | Mean rank change | Approx. 95% interval |",
              "|---:|---:|---:|---:|---:|---:|"]
    for r in paired:
        lines.append(
            f"| {r['bigzone_copies']} | {r['paired_games']} | {r['mean_net_worth_delta']:+,.0f} | "
            f"[{r['net_worth_ci_low']:+,.0f}, {r['net_worth_ci_high']:+,.0f}] | "
            f"{r['mean_rank_delta']:+.2f} | [{r['rank_ci_low']:+.2f}, {r['rank_ci_high']:+.2f}] |"
        )
    lines += ["", "## Results for the other high-performing bots", "",
              "| BigZone copies | Bot | Seats | Mean net worth | Mean cash | Mean rank | Wins | Qualified |",
              "|---:|---|---:|---:|---:|---:|---:|---:|"]
    for r in sorted(opponent_rows, key=lambda x: (int(x["scenario_bigzone_copies"]), -x["mean_net_worth"])):
        lines.append(
            f"| {r['scenario_bigzone_copies']} | {r['bot']} | {r['seats']} | {r['mean_net_worth']:,.0f} | "
            f"{r['mean_cash']:,.0f} | {r['mean_rank']:.2f} | {r['wins']} | "
            f"{r['qualified']}/{r['seats']} ({r['qualification_rate']:.0%}) |"
        )
    if not chart_note:
        lines += ["", "![BigZoneFighter net worth and rank by clone count](crowding.png)"]
    else:
        lines += ["", chart_note]
    lines += ["", "See `games.csv` for each seat/game and `records/` for full game records.", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games-per-scenario", type=int, default=GAMES_PER_SCENARIO)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--out", default="svai/benchmark/bigzone-crowding-100-seed-2026-12-05")
    args = parser.parse_args()
    if args.games_per_scenario < 1 or args.workers < 1:
        parser.error("games-per-scenario and workers must be positive")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    records = out / "records"
    records.mkdir(parents=True, exist_ok=True)
    import torch
    stats_device = "cuda" if torch.cuda.is_available() else "cpu"
    gpu_name = torch.cuda.get_device_name(0) if stats_device == "cuda" else None
    tasks = []
    for si, count in enumerate(SCENARIOS):
        for gi in range(args.games_per_scenario):
            seed = START_SEED + gi
            tasks.append((si, gi, count, seed, str(records)))
    start = time.monotonic()
    if args.workers == 1:
        result_sets = [play_one(t) for t in tasks]
    else:
        with mp.get_context("spawn").Pool(args.workers) as pool:
            result_sets = pool.map(play_one, tasks, chunksize=1)
    elapsed = time.monotonic() - start
    rows = [r for result in result_sets for r in result]
    by_scenario = aggregate([r for r in rows if r["bot"] == "bigzone_fighter"],
                            ("scenario_bigzone_copies",), stats_device)
    opponent_rows = aggregate([r for r in rows if r["bot"] != "bigzone_fighter"],
                              ("scenario_bigzone_copies", "bot"), stats_device)
    by_scenario.sort(key=lambda r: int(r["scenario_bigzone_copies"]))
    opponent_rows.sort(key=lambda r: (int(r["scenario_bigzone_copies"]), r["bot"]))
    write_csv(out / "games.csv", rows)
    write_csv(out / "bigzone_by_crowding.csv", by_scenario)
    write_csv(out / "opponents_by_crowding.csv", opponent_rows)
    paired = paired_deltas(rows)
    write_csv(out / "paired_deltas.csv", paired)
    chart_note = make_chart(by_scenario, opponent_rows, out / "crowding.png")
    (out / "report.md").write_text(
        make_report(by_scenario, opponent_rows, paired, args.games_per_scenario, args.workers,
                    elapsed, START_SEED, chart_note, stats_device, gpu_name), encoding="utf-8")
    (out / "run.json").write_text(json.dumps({
        "games_per_scenario": args.games_per_scenario,
        "scenario_bigzone_copies": SCENARIOS,
        "opponents": OPPONENTS,
        "common_seeds_across_scenarios": True,
        "ticks": TICKS,
        "workers": args.workers,
        "statistics_device": stats_device,
        "gpu_name": gpu_name,
        "elapsed_seconds": elapsed,
        "start_seed": START_SEED,
    }, indent=2), encoding="utf-8")
    print(f"completed {len(tasks)} games across {len(SCENARIOS)} crowding levels in {elapsed:.1f}s -> {out}", flush=True)


if __name__ == "__main__":
    main()
