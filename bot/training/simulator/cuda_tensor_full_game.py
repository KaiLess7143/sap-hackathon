"""Full-game paired benchmark for resident CUDA tensor gameplay.

Auctions use the existing CPU Engine. A resident ``CudaTensorEngine`` then
receives batch-native StrongBot actions and advances every PLAYING tick on the
GPU. The CPU reference uses the same seeds, profiles, and per-game action
orders. Periodic writeback compares economic state without copying it every
tick, so the benchmark exposes both throughput and transfer costs.

Short parity smoke after the action helper is available:
    python -m bot.training.simulator.cuda_tensor_full_game --games 1 --ticks 20
"""
from __future__ import annotations

import argparse
import copy
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any

import torch

from .bench_batch import _profiles
from .cuda_full_game import _finish_auction, _new_game
from .engine import PLAYING, Engine
from .map_loader import load_map


def _load_cuda_api(device: str):
    try:
        from .cuda_strongbot_actions import apply_strongbot_actions
        from .cuda_tensor_engine import CudaTensorEngine
    except Exception as exc:
        raise RuntimeError(f"resident CUDA action/engine API is not ready: {exc}") from exc
    if not torch.cuda.is_available() and str(device).startswith("cuda"):
        raise RuntimeError("CUDA was requested but PyTorch cannot access it")
    return CudaTensorEngine, apply_strongbot_actions


def _economic_snapshot(engine: Engine) -> tuple:
    teams = []
    for tid, team in engine.teams.items():
        contracts = tuple(
            (c.id, c.team_id, c.supplier_id, c.store_id, c.quantity_per_tick,
             c.offered_price, c.duration_ticks, c.submitted_tick, c.status,
             c.start_tick, c.end_tick)
            for c in team.contracts.values()
        )
        teams.append((tid, team.balance, team.total_revenue, tuple(sorted(team.owned_stores)),
                      team.disqualified, team.identified, contracts))
    return (
        engine.phase, engine.tick, tuple(engine.store_owner), tuple(engine.store_rating),
        tuple(engine.store_price), tuple(engine.store_stock), tuple(engine.supplier_used_capacity),
        tuple(teams), engine._next_contract_id,
        tuple((tid, engine.net_worth(tid), engine.classification(tid)) for tid in engine.teams),
    )


def _assert_same(cpu: Engine, gpu: Engine, game_index: int, tick: int) -> float:
    left = _economic_snapshot(cpu)
    right = _economic_snapshot(gpu)
    # Ratings are checked with the tolerance used by the tensor-engine parity
    # checker; every other field in the snapshot must match exactly.
    exact_left = left[:3] + left[4:]
    exact_right = right[:3] + right[4:]
    if exact_left != exact_right:
        raise AssertionError(f"game {game_index}, tick {tick}: CPU/GPU economic state differs")
    rating_delta = max(abs(a - b) for a, b in zip(cpu.store_rating, gpu.store_rating))
    if rating_delta > 1e-6:
        raise AssertionError(f"game {game_index}, tick {tick}: rating drift {rating_delta} > 1e-6")
    return rating_delta


def _leaderboard(engine: Engine, profiles: list[dict[str, int]]) -> list[dict[str, Any]]:
    worth = [engine.net_worth(tid) for tid in engine.teams]
    qualified = [engine.classification(tid) is None for tid in engine.teams]
    ranks = [1 + sum((qualified[other], worth[other]) >= (qualified[tid], worth[tid])
                     for other in engine.teams if other != tid)
             for tid in engine.teams]
    return [
        {"team_id": tid, **profiles[tid], "net_worth": worth[tid], "rank": ranks[tid],
         "qualified": qualified[tid], "cash": engine.teams[tid].balance,
         "revenue": engine.teams[tid].total_revenue,
         "stores": len(engine.teams[tid].owned_stores)}
        for tid in engine.teams
    ]


def _summarize(games: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = []
    for tid in range(20):
        rows = [game["agents"][tid] for game in games]
        nw = [row["net_worth"] for row in rows]
        ranks = [row["rank"] for row in rows]
        summaries.append({
            "team_id": tid,
            "profile": {name: rows[0][name] for name in ("max_bid", "price", "quantity")},
            "mean_net_worth": statistics.mean(nw),
            "median_net_worth": statistics.median(nw),
            "mean_rank": statistics.mean(ranks),
            "wins": sum(rank == 1 for rank in ranks),
            "qualification_rate": statistics.mean(float(row["qualified"]) for row in rows),
            "mean_cash": statistics.mean(row["cash"] for row in rows),
            "mean_revenue": statistics.mean(row["revenue"] for row in rows),
        })
    return summaries


def run_benchmark(games: int = 4, ticks: int = 500, seed: int = 20261206,
                  device: str = "cuda", check_every: int = 25,
                  prepared_engines: list[Engine] | None = None,
                  prepared_auction_seconds: float = 0.0,
                  prepared_seeds: list[int] | None = None,
                  scenario_label: str = "bundled_default_exact") -> dict[str, Any]:
    if type(games) is not int or games < 1:
        raise ValueError("games must be a positive integer")
    if type(ticks) is not int or ticks < 1:
        raise ValueError("ticks must be a positive integer")
    if type(check_every) is not int or check_every < 1:
        raise ValueError("check_every must be a positive integer")
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    CudaTensorEngine, apply_strongbot_actions = _load_cuda_api(device)

    profiles = _profiles(20)
    cpu_engines = []
    gpu_shadows = []
    bots = []
    setup_auction_seconds = prepared_auction_seconds
    if prepared_engines is None:
        game_map = load_map()  # fixed official base map; no generated variants
        for game_index in range(games):
            engine, game_bots, game_profiles = _new_game(game_map, seed + game_index, ticks)
            if game_profiles != profiles:
                raise AssertionError("StrongBot profile list changed during batch construction")
            started = time.perf_counter()
            _finish_auction(engine, game_bots)
            setup_auction_seconds += time.perf_counter() - started
            if engine.phase != PLAYING:
                raise AssertionError(f"game {game_index}: CPU auction did not enter PLAYING")
            cpu_engines.append(engine)
            gpu_shadows.append(copy.deepcopy(engine))
            bots.append(game_bots)
    else:
        if len(prepared_engines) != games:
            raise ValueError("prepared_engines length must equal games")
        if prepared_seeds is not None and len(prepared_seeds) != games:
            raise ValueError("prepared_seeds length must equal games")
        first_map = prepared_engines[0].map
        first_topology = (len(first_map.zones), len(first_map.stores), len(first_map.suppliers),
                          tuple(tuple(s.zone_ids) for s in first_map.stores))
        for game_index, prepared in enumerate(prepared_engines):
            if prepared.phase != PLAYING:
                raise ValueError(f"prepared game {game_index} is not in PLAYING")
            if prepared.playing_ticks != ticks:
                raise ValueError(f"prepared game {game_index} has {prepared.playing_ticks} ticks, expected {ticks}")
            game_map = prepared.map
            topology = (len(game_map.zones), len(game_map.stores), len(game_map.suppliers),
                        tuple(tuple(s.zone_ids) for s in game_map.stores))
            if topology != first_topology:
                raise ValueError("all prepared games in one CUDA batch must share identical map topology")
            engine = copy.deepcopy(prepared)
            game_bots = [StrongBot(tid, **profiles[tid]) for tid in range(20)]
            cpu_engines.append(engine)
            gpu_shadows.append(copy.deepcopy(engine))
            bots.append(game_bots)

    if device.startswith("cuda"):
        torch.cuda.synchronize(device)
        torch.cuda.reset_peak_memory_stats(device)
    started = time.perf_counter()
    state = CudaTensorEngine.from_engines(gpu_shadows, device=device)
    if device.startswith("cuda"):
        torch.cuda.synchronize(device)
    pack_seconds = time.perf_counter() - started
    _assert_same(cpu_engines[0], gpu_shadows[0], 0, 0)

    profile_batch = profiles  # one profile per stable team ID, shared across games
    cpu_action_seconds = cuda_action_seconds = 0.0
    cpu_step_seconds = cuda_step_seconds = 0.0
    check_writeback_seconds = check_compare_seconds = 0.0
    max_rating_delta = 0.0
    for tick in range(ticks):
        orders: list[list[int]] = []
        action_started = time.perf_counter()
        for engine, game_bots in zip(cpu_engines, bots, strict=True):
            order = game_bots[:]
            engine.rng.shuffle(order)
            team_order = [bot.team_id for bot in order]
            if sorted(team_order) != list(range(20)):
                raise AssertionError(f"game has invalid team action order at tick {tick}: {team_order}")
            orders.append(team_order)
            for bot in order:
                bot.act_playing(engine)
        cpu_action_seconds += time.perf_counter() - action_started

        action_order = torch.tensor(orders, dtype=torch.int64, device=state.device)
        action_started = time.perf_counter()
        apply_strongbot_actions(state, profile_batch, action_order)
        cuda_action_seconds += time.perf_counter() - action_started

        cpu_started = time.perf_counter()
        for engine in cpu_engines:
            engine.step_tick()
        cpu_step_seconds += time.perf_counter() - cpu_started

        cuda_started = time.perf_counter()
        state.step_tick()
        if state.device.type == "cuda":
            torch.cuda.synchronize(state.device)
        cuda_step_seconds += time.perf_counter() - cuda_started

        if (tick + 1) % check_every == 0 or tick + 1 == ticks:
            started = time.perf_counter()
            state.write_back(gpu_shadows, sync_public_memory=False)
            if state.device.type == "cuda":
                torch.cuda.synchronize(state.device)
            check_writeback_seconds += time.perf_counter() - started
            started = time.perf_counter()
            for game_index, (cpu_engine, gpu_engine) in enumerate(zip(cpu_engines, gpu_shadows, strict=True)):
                max_rating_delta = max(max_rating_delta,
                                       _assert_same(cpu_engine, gpu_engine, game_index, tick + 1))
            check_compare_seconds += time.perf_counter() - started

    peak_bytes = (torch.cuda.max_memory_allocated(state.device)
                  if state.device.type == "cuda" else None)
    cpu_total = setup_auction_seconds + cpu_action_seconds + cpu_step_seconds
    cuda_total = (setup_auction_seconds + pack_seconds + cuda_action_seconds + cuda_step_seconds
                  + check_writeback_seconds + check_compare_seconds)
    cpu_games = [
        {"episode": i, "seed": prepared_seeds[i] if prepared_seeds is not None else seed + i,
         "agents": _leaderboard(engine, profiles)}
        for i, engine in enumerate(cpu_engines)
    ]
    gpu_games = [
        {"episode": i, "seed": prepared_seeds[i] if prepared_seeds is not None else seed + i,
         "agents": _leaderboard(engine, profiles)}
        for i, engine in enumerate(gpu_shadows)
    ]
    if cpu_games != gpu_games:
        raise AssertionError("final CPU and GPU per-agent leaderboards differ")
    return {
        "backend": str(state.device), "map": scenario_label,
        "teams": 20, "games": games, "ticks": ticks,
        "seed_start": min(prepared_seeds) if prepared_seeds else seed,
        "seed_end": max(prepared_seeds) if prepared_seeds else seed + games - 1,
        "auction_backend": "cpu", "action_policy": "20 fixed StrongBot profiles",
        "parity": "economic state exact; store rating tolerance 1e-6; checked at requested intervals",
        "public_memory_compared": False,
        "timing_note": "End-to-end path component sums include CPU auctions, actions, CUDA pack, GPU actions/ticks, writeback and parity checks.",
        "cpu_end_to_end_seconds": cpu_total,
        "cuda_end_to_end_seconds": cuda_total,
        "cpu_setup_auction_seconds": setup_auction_seconds,
        "cuda_setup_auction_seconds": setup_auction_seconds,
        "cuda_pack_seconds": pack_seconds,
        "cpu_action_seconds": cpu_action_seconds,
        "cuda_action_seconds": cuda_action_seconds,
        "cpu_transition_seconds": cpu_step_seconds,
        "cuda_resident_transition_seconds": cuda_step_seconds,
        "cuda_writeback_seconds": check_writeback_seconds,
        "cuda_parity_compare_seconds": check_compare_seconds,
        "cpu_games_per_second": games / cpu_total if cpu_total else 0.0,
        "cuda_games_per_second": games / cuda_total if cuda_total else 0.0,
        "cuda_games_per_hour": games * 3600 / cuda_total if cuda_total else 0.0,
        "cpu_agent_ticks_per_second": games * 20 * ticks / cpu_total if cpu_total else 0.0,
        "cuda_agent_ticks_per_second": games * 20 * ticks / cuda_total if cuda_total else 0.0,
        "speedup": cpu_total / cuda_total if cuda_total else 0.0,
        "max_rating_abs_delta": max_rating_delta,
        "peak_cuda_bytes": peak_bytes,
        "agents": _summarize(gpu_games),
        "cpu_games": cpu_games,
        "cuda_games": gpu_games,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--check-every", type=int, default=25)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    try:
        report = run_benchmark(args.games, args.ticks, args.seed, args.device, args.check_every)
    except (RuntimeError, ValueError, AssertionError, AttributeError) as exc:
        parser.error(str(exc))
    # Keep console output compact; the optional JSON file contains per-seat rows.
    compact = {key: value for key, value in report.items()
               if key not in ("agents", "cpu_games", "cuda_games")}
    print(json.dumps(compact, indent=2))
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
