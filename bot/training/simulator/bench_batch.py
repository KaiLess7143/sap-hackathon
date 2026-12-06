"""CPU baseline benchmark for independent 20-team, 500-tick Engine games.

Run with ``python -m bot.training.simulator.bench_batch``. This is a simulator
throughput benchmark, not an RL training entrypoint. It reports per-seat
results and aggregate games/second so a future batched CUDA backend has a
comparable baseline.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import statistics
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .engine import AUCTION, PLAYING, Engine
from .map_loader import load_map
from .rules import GameRules
from .strong_bot import StrongBot


def _profiles(team_count: int) -> list[dict[str, int]]:
    """Fixed, diverse StrongBot parameter profiles for stable seat reporting."""
    prices = (34, 38, 41, 44, 47, 50, 53, 56)
    quantities = (15, 18, 20, 22, 24, 26, 28, 30)
    bids = (42_000, 45_000, 48_000, 52_000, 56_000)
    return [
        {"price": prices[i % len(prices)],
         "quantity": quantities[(i * 3) % len(quantities)],
         "max_bid": bids[(i * 2) % len(bids)]}
        for i in range(team_count)
    ]


def _run_one(args: tuple[int, int, int, str | None]) -> dict:
    episode_index, seed, playing_ticks, map_path = args
    rng = random.Random(seed)
    game_map = load_map(map_path)
    team_ids = list(range(20))
    profiles = _profiles(len(team_ids))
    bots = [StrongBot(team_id, **profile) for team_id, profile in zip(team_ids, profiles)]
    engine = Engine(game_map, team_ids, playing_ticks=playing_ticks, rng=rng)

    # Match the training/evaluation auction loop: every 500 virtual ms, all
    # contenders decide, requests are shuffled, then the auction clock moves.
    while engine.phase == AUCTION:
        requests = []
        for bot in bots:
            store_id, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store_id)
            if auction is not None:
                requests.append((bot.team_id, auction.id, amount))
        rng.shuffle(requests)
        for team_id, round_id, amount in requests:
            if amount is not None:
                engine.submit_bid(team_id, round_id, amount)
        engine.advance_auction(500)

    while engine.phase == PLAYING:
        order = bots[:]
        rng.shuffle(order)
        for bot in order:
            bot.act_playing(engine)
        engine.step_tick()

    qualified = [engine.classification(tid) is None for tid in team_ids]
    worths = [engine.net_worth(tid) for tid in team_ids]
    ranks = [1 + sum((qualified[other], worths[other]) >= (qualified[tid], worths[tid])
                     for other in team_ids if other != tid)
             for tid in team_ids]
    return {
        "episode": episode_index,
        "seed": seed,
        "agents": [
            {"agent": f"agent_{tid:02d}", "team_id": tid,
             **profiles[tid], "net_worth": worths[tid], "rank": ranks[tid],
             "qualified": qualified[tid], "final_cash": engine.teams[tid].balance,
             "revenue": engine.teams[tid].total_revenue,
             "stores": len(engine.teams[tid].owned_stores)}
            for tid in team_ids
        ],
    }


def _summarize(games: list[dict]) -> list[dict]:
    rows = []
    for tid in range(20):
        values = [g["agents"][tid] for g in games]
        worth = [r["net_worth"] for r in values]
        ranks = [r["rank"] for r in values]
        rows.append({
            "agent": f"agent_{tid:02d}",
            "profile": f"bid={values[0]['max_bid']},price={values[0]['price']},qty={values[0]['quantity']}",
            "games": len(values),
            "mean_net_worth": statistics.mean(worth),
            "median_net_worth": statistics.median(worth),
            "mean_rank": statistics.mean(ranks),
            "wins": sum(rank == 1 for rank in ranks),
            "qualification_rate": statistics.mean(float(r["qualified"]) for r in values),
            "mean_final_cash": statistics.mean(r["final_cash"] for r in values),
            "mean_revenue": statistics.mean(r["revenue"] for r in values),
            "mean_stores": statistics.mean(r["stores"] for r in values),
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=4)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--playing-ticks", type=int, default=500)
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    parser.add_argument("--map", dest="map_path", default=None,
                        help="map config directory or runtime snapshot (defaults to bundled base map)")
    parser.add_argument("--json", dest="json_path", type=Path)
    parser.add_argument("--csv", dest="csv_path", type=Path)
    args = parser.parse_args()
    if args.episodes < 1 or args.playing_ticks < 1 or args.workers < 1:
        parser.error("episodes, playing-ticks and workers must be positive")

    jobs = [(i, args.seed + i, args.playing_ticks, args.map_path) for i in range(args.episodes)]
    started = time.perf_counter()
    if args.workers == 1:
        games = [_run_one(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            games = list(pool.map(_run_one, jobs, chunksize=1))
    elapsed = time.perf_counter() - started
    rows = _summarize(games)
    payload = {
        "backend": "cpu_engine",
        "map": "bundled_default" if args.map_path is None else args.map_path,
        "teams": 20,
        "playing_ticks": args.playing_ticks,
        "episodes": args.episodes,
        "workers": args.workers,
        "seed_start": args.seed,
        "elapsed_seconds": elapsed,
        "games_per_second": len(games) / elapsed if elapsed else 0.0,
        "agents": rows,
        "games": games,
    }
    print(f"backend=cpu_engine games={len(games)} teams=20 ticks={args.playing_ticks} "
          f"workers={args.workers} elapsed={elapsed:.3f}s "
          f"games_per_second={payload['games_per_second']:.3f}")
    print("agent        mean_nw       median_nw   mean_rank wins qual%  mean_cash   mean_rev")
    for row in rows:
        print(f"{row['agent']:10s} {row['mean_net_worth']:12.1f} {row['median_net_worth']:12.1f} "
              f"{row['mean_rank']:9.2f} {row['wins']:4d} {row['qualification_rate'] * 100:5.1f}% "
              f"{row['mean_final_cash']:10.1f} {row['mean_revenue']:10.1f}")

    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    if args.csv_path:
        args.csv_path.parent.mkdir(parents=True, exist_ok=True)
        with args.csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
