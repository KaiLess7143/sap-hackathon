"""Run paired CPU/CUDA gameplay from calibrated real-field auction states.

This uses the practice-server maps and sale-calibrated auction field from
``openspec/changes/catalog-strategies/real-field/calibrated.py``. PLAYING
actions remain the same fixed StrongBot profiles as the CUDA prototype, so
this validates realistic starting states and economic transitions, not real
opponent pricing/supply behavior.

The batch uses one map topology at a time; ``--map-index`` selects the map
whose seed class will be sampled. Execute through the Colab GPU runner.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

from .bench_batch import _profiles
from .cuda_tensor_full_game import _leaderboard, run_benchmark
from .engine import AUCTION, PLAYING, Engine
from .map_loader import load_runtime_map
from .rules import GameRules
from .strong_bot import StrongBot


def _load_calibrated_field():
    repo = Path(__file__).resolve().parents[3]
    field_dir = repo / "openspec" / "changes" / "catalog-strategies" / "real-field"
    if str(field_dir) not in sys.path:
        sys.path.insert(0, str(field_dir))
    spec = importlib.util.spec_from_file_location("spicerush_calibrated_field", field_dir / "calibrated.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load calibrated field from {field_dir}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _auction_only(engine: Engine, bots) -> None:
    """Use calibrated.py's rival policies and the same 250ms auction cadence."""
    while engine.phase == AUCTION:
        requests = []
        for bot in bots:
            store, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store)
            if auction and amount is not None:
                requests.append((bot.team_id, auction.id, amount))
        engine.rng.shuffle(requests)
        for team_id, round_id, amount in requests:
            engine.submit_bid(team_id, round_id, amount)
        engine.advance_auction(250)
    if engine.phase != PLAYING:
        raise RuntimeError(f"calibrated auction ended in unexpected phase {engine.phase!r}")


def prepare_calibrated_engines(games: int, ticks: int, seed: int,
                               map_index: int) -> tuple[list[Engine], float, list[int], list[int]]:
    """Build a same-map batch with the calibrated 19-rival field and winner bot."""
    if type(games) is not int or games < 1:
        raise ValueError("games must be a positive integer")
    if type(ticks) is not int or ticks < 1:
        raise ValueError("ticks must be a positive integer")
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    field = _load_calibrated_field()
    if not 0 <= map_index < len(field.MAPS):
        raise ValueError(f"map_index must be in [0, {len(field.MAPS) - 1}]")
    map_data = field.MAPS[map_index]
    game_map = load_runtime_map(map_data)
    engines: list[Engine] = []
    candidate_teams: list[int] = []
    auction_seconds = 0.0
    map_stride = len(field.MAPS)
    first_seed = seed + ((map_index - seed % map_stride) % map_stride)
    game_seeds: list[int] = []
    for game_index in range(games):
        game_seed = first_seed + game_index * map_stride
        rng = random.Random(game_seed)
        candidate = rng.randrange(20)
        engine = Engine(game_map, list(range(20)), starting_balance=100_000,
                        playing_ticks=ticks, rng=random.Random(rng.getrandbits(32)),
                        rules=GameRules(auction_round_duration_ms=10_000))
        market = field.Market(game_seed)
        rivals = [team for team in range(20) if team != candidate]
        bots = [field.STYLES["winner"](team) if team == candidate else
                (field.STRONG if team % 2 else field.WEAKER)(team, market, rivals)
                for team in range(20)]
        bots[candidate].cfg.update(timing="open", jump_when_securing=False)
        started = time.perf_counter()
        _auction_only(engine, bots)
        auction_seconds += time.perf_counter() - started
        engines.append(engine)
        candidate_teams.append(candidate)
        game_seeds.append(game_seed)
    return engines, auction_seconds, candidate_teams, game_seeds


def _cpu_multiprocess_game(job: tuple[int, int, int]) -> dict:
    """Independent CPU worker for a matching real-map/calibrated-auction game."""
    seed, ticks, map_index = job
    engines, _, _, game_seeds = prepare_calibrated_engines(1, ticks, seed, map_index)
    engine = engines[0]
    profiles = _profiles(20)
    bots = [StrongBot(tid, **profiles[tid]) for tid in range(20)]
    while engine.phase == PLAYING:
        order = bots[:]
        engine.rng.shuffle(order)
        for bot in order:
            bot.act_playing(engine)
        engine.step_tick()
    return {"episode": 0, "seed": game_seeds[0], "agents": _leaderboard(engine, profiles)}


def run_real_field_benchmark(games: int = 4, ticks: int = 500, seed: int = 990_000,
                             map_index: int = 0, device: str = "cuda",
                             check_every: int = 25, cpu_workers: int = 2) -> dict[str, Any]:
    if type(cpu_workers) is not int or cpu_workers < 1:
        raise ValueError("cpu_workers must be a positive integer")
    engines, auction_seconds, candidate_teams, game_seeds = prepare_calibrated_engines(
        games, ticks, seed, map_index)
    cpu_jobs = [(game_seed, ticks, map_index) for game_seed in game_seeds]
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=min(cpu_workers, games, os.cpu_count() or cpu_workers)) as pool:
        cpu_parallel_games = list(pool.map(_cpu_multiprocess_game, cpu_jobs))
    cpu_parallel_seconds = time.perf_counter() - started

    # Run multiprocessing before initializing CUDA; forking a live CUDA context is unsafe.
    report = run_benchmark(
        games=games, ticks=ticks, seed=game_seeds[0], device=device, check_every=check_every,
        prepared_engines=engines, prepared_auction_seconds=auction_seconds,
        prepared_seeds=game_seeds,
        scenario_label=f"practice_real_map_{map_index}_calibrated_auction",
    )
    # Normalize episode indexes; ProcessPool.map preserves the requested seed order.
    for episode, game in enumerate(cpu_parallel_games):
        game["episode"] = episode
    if cpu_parallel_games != report["cuda_games"]:
        raise AssertionError("multiprocess CPU and CUDA real-field leaderboards differ")
    report["candidate_strategy"] = "winner auction vs calibrated 19-rival field"
    report["candidate_team_ids"] = candidate_teams
    report["game_seeds"] = game_seeds
    report["auction_model"] = "real sale-price calibrated; map selected from real-field real_maps.json"
    report["playing_opponents"] = "20 fixed StrongBot profiles; not real opponent behavior"
    report["seed_stride"] = len(_load_calibrated_field().MAPS)
    report["cpu_multiprocess_workers"] = min(cpu_workers, games, os.cpu_count() or cpu_workers)
    report["cpu_multiprocess_end_to_end_seconds"] = cpu_parallel_seconds
    report["cpu_multiprocess_games_per_second"] = games / cpu_parallel_seconds if cpu_parallel_seconds else 0.0
    report["cuda_vs_cpu_multiprocess_speedup"] = (
        cpu_parallel_seconds / report["cuda_end_to_end_seconds"]
        if report["cuda_end_to_end_seconds"] else 0.0
    )
    report["cpu_multiprocess_games"] = cpu_parallel_games
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=4)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--seed", type=int, default=990_000)
    parser.add_argument("--map-index", type=int, default=0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--check-every", type=int, default=25)
    parser.add_argument("--cpu-workers", type=int, default=2)
    parser.add_argument("--json", dest="json_path", type=Path)
    args = parser.parse_args()
    report = run_real_field_benchmark(args.games, args.ticks, args.seed,
                                      args.map_index, args.device, args.check_every,
                                      args.cpu_workers)
    compact = {key: value for key, value in report.items()
               if key not in ("agents", "cpu_games", "cuda_games", "cpu_multiprocess_games")}
    print(json.dumps(compact, indent=2))
    if args.json_path:
        args.json_path.parent.mkdir(parents=True, exist_ok=True)
        args.json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
