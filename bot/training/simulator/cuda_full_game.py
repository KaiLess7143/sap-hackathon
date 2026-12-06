"""Paired full-game throughput probe for CPU and batched CUDA transitions.

Uses the exact bundled base map, CPU auctions, and 20 fixed StrongBot profiles.
Each pair starts from the same seed. The same per-tick action order is applied
to both games; all engine state and every team's final leaderboard row are
compared. Timings include setup, auctions, bot decisions, tensor transfers,
CUDA synchronization, and parity checks. This is a benchmark, not training.

Short parity smoke:
    python -m bot.training.simulator.cuda_full_game --games 1 --ticks 5
Full 500-tick measurement:
    python -m bot.training.simulator.cuda_full_game --games 16 --ticks 500
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any

import torch

from .bench_batch import _profiles
from .engine import AUCTION, PLAYING, Engine
from .map_loader import load_map
from .strong_bot import StrongBot


def _load_backend(device: str):
    """Use the separately developed batched backend without CPU fallback."""
    try:
        from .cuda_benchmark import CudaBatchGameplay
    except Exception as exc:
        raise RuntimeError(f"cannot load CudaBatchGameplay backend: {exc}") from exc
    return CudaBatchGameplay(device)


def _new_game(game_map, seed: int, ticks: int):
    rng = random.Random(seed)
    team_ids = list(range(20))
    profiles = _profiles(len(team_ids))
    bots = [StrongBot(tid, **profile) for tid, profile in zip(team_ids, profiles)]
    engine = Engine(game_map, team_ids, playing_ticks=ticks, rng=rng)
    return engine, bots, profiles


def _finish_auction(engine: Engine, bots: list[StrongBot]) -> None:
    """Run the calibrated existing auction scheduler entirely on CPU."""
    while engine.phase == AUCTION:
        requests = []
        for bot in bots:
            store_id, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store_id)
            if auction is not None:
                requests.append((bot.team_id, auction.id, amount))
        engine.rng.shuffle(requests)
        for team_id, round_id, amount in requests:
            if amount is not None:
                engine.submit_bid(team_id, round_id, amount)
        engine.advance_auction(500)


def _snapshot(engine: Engine) -> tuple:
    teams = []
    for tid, team in engine.teams.items():
        contracts = tuple(
            (c.id, c.team_id, c.supplier_id, c.store_id, c.quantity_per_tick,
             c.offered_price, c.duration_ticks, c.submitted_tick, c.status,
             c.start_tick, c.end_tick)
            for c in team.contracts.values()
        )
        teams.append((tid, team.balance, team.identified, team.disqualified,
                      team.total_revenue, tuple(sorted(team.owned_stores)), contracts))
    rounds = tuple(
        (r.id, r.store_id, r.ends_at_ms, tuple((b.team_id, b.amount, b.timestamp_ms) for b in r.bids),
         r.status, r.winner, r.win_outcome)
        for r in engine.auction_rounds.values()
    )
    memory = engine.public_memory
    public = (
        tuple((tid, tuple(bids)) for tid, bids in sorted(memory.bids.items())),
        tuple(sorted(memory._seen_round_high.items())),
        tuple(sorted(memory._prior_balance.items())),
        tuple(sorted(memory.balance_change.items())),
        tuple(tuple(values) for values in memory.supplier_use),
    )
    scores = tuple((tid, engine.net_worth(tid), engine.classification(tid)) for tid in engine.teams)
    return (
        engine.phase, engine.tick, engine.now_ms, engine._auction_index,
        tuple(engine.store_owner), tuple(engine.store_rating), tuple(engine.store_price),
        tuple(engine.store_stock), tuple(engine.supplier_used_capacity), tuple(teams),
        rounds, public, scores,
    )


def _assert_same(cpu: Engine, cuda: Engine, game_index: int, tick: str | int) -> None:
    if cpu.rng.getstate() != cuda.rng.getstate():
        raise AssertionError(f"game {game_index}, tick {tick}: RNG states differ")
    if _snapshot(cpu) != _snapshot(cuda):
        raise AssertionError(f"game {game_index}, tick {tick}: CPU and CUDA engine states differ")


def _results(engine: Engine, profiles: list[dict[str, int]]) -> list[dict[str, Any]]:
    worth = [engine.net_worth(tid) for tid in engine.teams]
    qualified = [engine.classification(tid) is None for tid in engine.teams]
    rank = [
        1 + sum((qualified[other], worth[other]) >= (qualified[tid], worth[tid])
                for other in engine.teams if other != tid)
        for tid in engine.teams
    ]
    return [
        {"team_id": tid, **profiles[tid], "net_worth": worth[tid], "rank": rank[tid],
         "qualified": qualified[tid], "final_cash": engine.teams[tid].balance,
         "revenue": engine.teams[tid].total_revenue,
         "stores": len(engine.teams[tid].owned_stores)}
        for tid in engine.teams
    ]


def _aggregate(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for tid in range(20):
        values = [game["agents"][tid] for game in games]
        nws = [r["net_worth"] for r in values]
        ranks = [r["rank"] for r in values]
        rows.append({
            "team_id": tid,
            "profile": {key: values[0][key] for key in ("max_bid", "price", "quantity")},
            "mean_net_worth": statistics.mean(nws),
            "median_net_worth": statistics.median(nws),
            "mean_rank": statistics.mean(ranks),
            "wins": sum(r == 1 for r in ranks),
            "qualification_rate": statistics.mean(float(r["qualified"]) for r in values),
            "mean_final_cash": statistics.mean(r["final_cash"] for r in values),
            "mean_revenue": statistics.mean(r["revenue"] for r in values),
        })
    return rows


def run_full_game_benchmark(games: int = 2, ticks: int = 500, seed: int = 20261206,
                            device: str = "cuda") -> dict[str, Any]:
    if type(games) is not int or games < 1:
        raise ValueError("games must be a positive integer")
    if type(ticks) is not int or ticks < 1:
        raise ValueError("ticks must be a positive integer")
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    if device.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("CUDA was requested but torch.cuda.is_available() is false")
    accelerator = _load_backend(device)
    game_map = load_map()  # exact bundled official base map; no variants

    cpu_games = []
    cuda_games = []
    cpu_auction_seconds = 0.0
    cuda_auction_seconds = 0.0
    for index in range(games):
        game_seed = seed + index
        cpu_engine, cpu_bots, cpu_profiles = _new_game(game_map, game_seed, ticks)
        cuda_engine, cuda_bots, cuda_profiles = _new_game(game_map, game_seed, ticks)

        t0 = time.perf_counter()
        _finish_auction(cpu_engine, cpu_bots)
        cpu_auction_seconds += time.perf_counter() - t0
        t0 = time.perf_counter()
        _finish_auction(cuda_engine, cuda_bots)
        cuda_auction_seconds += time.perf_counter() - t0
        _assert_same(cpu_engine, cuda_engine, index, "post-auction")
        cpu_games.append((cpu_engine, cpu_bots, cpu_profiles))
        cuda_games.append((cuda_engine, cuda_bots, cuda_profiles))

    if accelerator.device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(accelerator.device)
        torch.cuda.synchronize(accelerator.device)
    cpu_action_seconds = cuda_action_seconds = 0.0
    cpu_transition_seconds = cuda_transition_seconds = parity_seconds = 0.0
    for tick in range(ticks):
        for index, ((cpu_engine, cpu_bots, _), (cuda_engine, cuda_bots, _)) in enumerate(
                zip(cpu_games, cuda_games, strict=True)):
            _assert_same(cpu_engine, cuda_engine, index, tick)
            rng_state = cpu_engine.rng.getstate()
            cpu_order = cpu_bots[:]
            cuda_order = cuda_bots[:]
            cpu_engine.rng.shuffle(cpu_order)
            cuda_engine.rng.shuffle(cuda_order)
            if [b.team_id for b in cpu_order] != [b.team_id for b in cuda_order]:
                raise AssertionError(f"game {index}, tick {tick}: shuffled action orders differ")
            if cpu_engine.rng.getstate() != cuda_engine.rng.getstate():
                raise AssertionError(f"game {index}, tick {tick}: post-shuffle RNG states differ")

            t0 = time.perf_counter()
            for bot in cpu_order:
                bot.act_playing(cpu_engine)
            cpu_action_seconds += time.perf_counter() - t0
            t0 = time.perf_counter()
            for bot in cuda_order:
                bot.act_playing(cuda_engine)
            cuda_action_seconds += time.perf_counter() - t0
            if cpu_engine.rng.getstate() != cuda_engine.rng.getstate():
                raise AssertionError(f"game {index}, tick {tick}: actions changed RNG asymmetrically")

        cpu_start = time.perf_counter()
        for engine, _, _ in cpu_games:
            engine.step_tick()
        cpu_transition_seconds += time.perf_counter() - cpu_start

        cuda_start = time.perf_counter()
        accelerator.step([engine for engine, _, _ in cuda_games])
        if accelerator.device.type == "cuda":
            torch.cuda.synchronize(accelerator.device)
        cuda_transition_seconds += time.perf_counter() - cuda_start

        parity_start = time.perf_counter()
        for index, ((cpu_engine, _, _), (cuda_engine, _, _)) in enumerate(
                zip(cpu_games, cuda_games, strict=True)):
            _assert_same(cpu_engine, cuda_engine, index, tick + 1)
        parity_seconds += time.perf_counter() - parity_start

    peak_memory = (torch.cuda.max_memory_allocated(accelerator.device)
                   if accelerator.device.type == "cuda" else None)
    cpu_results = [
        {"episode": i, "seed": seed + i, "agents": _results(engine, profiles)}
        for i, (engine, _, profiles) in enumerate(cpu_games)
    ]
    cuda_results = [
        {"episode": i, "seed": seed + i, "agents": _results(engine, profiles)}
        for i, (engine, _, profiles) in enumerate(cuda_games)
    ]
    if cpu_results != cuda_results:
        raise AssertionError("final CPU and CUDA per-agent leaderboards differ")

    # These are independent-path cost sums measured during paired runs: both
    # share the same CPU auction/action logic; CUDA adds sync and parity cost.
    cpu_total = cpu_auction_seconds + cpu_action_seconds + cpu_transition_seconds
    cuda_total = (cuda_auction_seconds + cuda_action_seconds + cuda_transition_seconds
                  + parity_seconds)
    return {
        "backend": str(accelerator.device),
        "map": "bundled_default_exact",
        "teams": 20,
        "games": games,
        "ticks": ticks,
        "seed_start": seed,
        "seed_end": seed + games - 1,
        "auction_backend": "cpu",
        "parity": "exact after every gameplay tick and final leaderboard",
        "timing_note": "Paired path component sums; includes CPU actions, host/device transfers, CUDA sync, and parity checks.",
        "cpu_end_to_end_seconds": cpu_total,
        "cuda_end_to_end_seconds_including_parity": cuda_total,
        "cpu_auction_seconds": cpu_auction_seconds,
        "cuda_auction_seconds": cuda_auction_seconds,
        "cpu_action_seconds": cpu_action_seconds,
        "cuda_action_seconds": cuda_action_seconds,
        "cpu_transition_seconds": cpu_transition_seconds,
        "cuda_batch_transition_seconds_including_transfers_and_sync": cuda_transition_seconds,
        "cuda_parity_check_seconds": parity_seconds,
        "cpu_games_per_second": games / cpu_total if cpu_total else 0.0,
        "cuda_games_per_second_including_parity": games / cuda_total if cuda_total else 0.0,
        "cuda_games_per_hour_including_parity": games * 3600 / cuda_total if cuda_total else 0.0,
        "cpu_agent_ticks_per_second": games * 20 * ticks / cpu_total if cpu_total else 0.0,
        "cuda_agent_ticks_per_second_including_parity": games * 20 * ticks / cuda_total if cuda_total else 0.0,
        "speedup_including_parity": cpu_total / cuda_total if cuda_total else 0.0,
        "peak_cuda_bytes": peak_memory,
        "agents": _aggregate(cuda_results),
        "cpu_games": cpu_results,
        "cuda_games": cuda_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=2)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    try:
        report = run_full_game_benchmark(args.games, args.ticks, args.seed, args.device)
    except (RuntimeError, ValueError, AssertionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
