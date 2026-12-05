"""Reproducible CPU benchmark for large 20-team SpiceRush game batches.

Example (100 games, 500 playing ticks):
    python -m bot.training.benchmark_batch --episodes 100 --seed 20261206

This runner intentionally uses the established CPU ``Engine`` reference. It
does not train or claim CUDA-simulator throughput. A CUDA backend can be added
here only after a supported simulator module passes fixed-action parity.
"""
from __future__ import annotations

import argparse
import csv
import random
import statistics
import time
from pathlib import Path
import torch

from .compare import DEFAULT_RIVAL_STYLES, ExpertBot, PolicyBot, run_episode
from .env import ActionSpaceSizes
from .checkpoint import validate_checkpoint
from .policy import SpiceRushPolicy
from .simulator.heuristic_bot import HeuristicBot, VARIED_CONFIGS
from .simulator.map_loader import load_map
from .simulator.rival_styles import STYLES
from .simulator.strong_bot import StrongBot

DEFAULT_TICKS = 500
DEFAULT_TEAMS = 20
DEFAULT_STARTING_BALANCE = 100_000


def _candidate_factory(name: str, checkpoint: str | None, device: str, game_map):
    if name == "strong_direct":
        return lambda: StrongBot(0)
    if name == "discrete_expert":
        return lambda: ExpertBot(0)
    if name == "heuristic":
        return lambda: HeuristicBot(0)
    if name in STYLES:
        style = STYLES[name]
        return lambda: style(0)
    if name == "RL":
        if not checkpoint:
            raise ValueError("candidate RL requires --checkpoint")
        state = torch.load(checkpoint, map_location=device, weights_only=False)
        validate_checkpoint(state)
        sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
        validate_checkpoint(state, sizes=sizes, game_map=game_map)
        policy = SpiceRushPolicy(sizes).to(device)
        policy.load_state_dict(state["policy"])
        policy.eval()
        return lambda: PolicyBot(0, policy, device)
    raise ValueError(f"unknown candidate {name!r}")


def run_benchmark(
    *,
    episodes: int,
    seed: int,
    playing_ticks: int = DEFAULT_TICKS,
    candidates: tuple[str, ...] = ("strong_direct",),
    checkpoint: str | None = None,
    device: str = "cpu",
    csv_path: str | None = None,
    progress_every: int = 10,
) -> dict[str, dict[str, float | int]]:
    """Run repeatable candidate batches against the same 19-style league.

    Candidate seat, opponent configurations, and engine randomness are derived
    from each episode seed. Each candidate gets the same seeds and seat for
    paired comparisons. The returned throughput covers complete game runs.
    """
    if type(episodes) is not int or episodes <= 0:
        raise ValueError("episodes must be a positive integer")
    if type(playing_ticks) is not int or playing_ticks <= 0:
        raise ValueError("playing_ticks must be a positive integer")
    if type(seed) is not int:
        raise TypeError("seed must be an integer")
    if type(progress_every) is not int or progress_every <= 0:
        raise ValueError("progress_every must be a positive integer")
    if not candidates or len(candidates) != len(set(candidates)):
        raise ValueError("candidates must be a non-empty sequence without duplicates")

    game_map = load_map()
    factories = {name: _candidate_factory(name, checkpoint, device, game_map) for name in candidates}
    styles = [DEFAULT_RIVAL_STYLES[i % len(DEFAULT_RIVAL_STYLES)] for i in range(DEFAULT_TEAMS - 1)]
    if len(styles) != DEFAULT_TEAMS - 1:
        raise AssertionError("benchmark must use exactly 19 opponents (20 teams total)")
    game_cfg = {
        "starting_balance": DEFAULT_STARTING_BALANCE,
        "playing_ticks": playing_ticks,
        "auction_decision_ms": 500,
        "rules": {},
    }

    output = Path(csv_path) if csv_path else None
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        csv_file = output.open("w", newline="", encoding="utf-8")
        writer = csv.DictWriter(csv_file, fieldnames=[
            "candidate", "episode", "seed", "seat", "teams", "playing_ticks",
            "net_worth", "rank", "qualified", "elapsed_seconds",
        ])
        writer.writeheader()
    else:
        csv_file = None
        writer = None

    summaries: dict[str, dict[str, float | int]] = {}
    try:
        for name, factory in factories.items():
            worths: list[float] = []
            ranks: list[int] = []
            qualified: list[bool] = []
            started = time.perf_counter()
            for ep in range(episodes):
                game_seed = seed + ep
                config_rng = random.Random(game_seed)
                rival_configs = [config_rng.choice(VARIED_CONFIGS) for _ in range(DEFAULT_TEAMS - 1)]
                seat = ep % DEFAULT_TEAMS
                torch.manual_seed(game_seed)
                t0 = time.perf_counter()
                net_worth, rank, has_store = run_episode(
                    game_map,
                    game_cfg,
                    game_seed,
                    rival_configs,
                    factory(),
                    rival_styles=styles,
                    learner_seat=seat,
                )
                game_elapsed = time.perf_counter() - t0
                worths.append(net_worth)
                ranks.append(rank)
                qualified.append(has_store)
                if writer:
                    writer.writerow({
                        "candidate": name,
                        "episode": ep,
                        "seed": game_seed,
                        "seat": seat,
                        "teams": DEFAULT_TEAMS,
                        "playing_ticks": playing_ticks,
                        "net_worth": f"{net_worth:.2f}",
                        "rank": rank,
                        "qualified": int(has_store),
                        "elapsed_seconds": f"{game_elapsed:.4f}",
                    })
                    csv_file.flush()
                if (ep + 1) % progress_every == 0 or ep + 1 == episodes:
                    elapsed = time.perf_counter() - started
                    print(f"{name}: {ep + 1}/{episodes} games | {elapsed:.1f}s | "
                          f"{(ep + 1) / max(elapsed, 1e-9):.3f} games/s")

            elapsed = time.perf_counter() - started
            summary: dict[str, float | int] = {
                "episodes": episodes,
                "teams": DEFAULT_TEAMS,
                "playing_ticks": playing_ticks,
                "seed_start": seed,
                "seed_end": seed + episodes - 1,
                "elapsed_seconds": elapsed,
                "games_per_second": episodes / max(elapsed, 1e-9),
                "games_per_hour": episodes * 3600 / max(elapsed, 1e-9),
                "ticks_per_second": episodes * playing_ticks / max(elapsed, 1e-9),
                "mean_net_worth": statistics.mean(worths),
                "median_net_worth": statistics.median(worths),
                "std_net_worth": statistics.pstdev(worths),
                "mean_rank": statistics.mean(ranks),
                "median_rank": statistics.median(ranks),
                "qualification_rate": sum(qualified) / episodes,
                "qualified_games": sum(qualified),
            }
            summaries[name] = summary
            print(
                f"\n{name} | CPU Engine | {DEFAULT_TEAMS} teams | {playing_ticks} ticks | "
                f"{episodes} games | {elapsed:.2f}s | {summary['games_per_second']:.3f} games/s "
                f"({summary['games_per_hour']:.1f}/hour) | "
                f"net worth mean/median/std {summary['mean_net_worth']:.0f}/"
                f"{summary['median_net_worth']:.0f}/{summary['std_net_worth']:.0f} | "
                f"rank mean/median {summary['mean_rank']:.2f}/{summary['median_rank']:.1f} | "
                f"qualified {summary['qualified_games']}/{episodes}"
            )
    finally:
        if csv_file:
            csv_file.close()
    return summaries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=100, help="games per candidate (default: 100)")
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--playing-ticks", type=int, default=DEFAULT_TICKS)
    parser.add_argument("--candidates", default="strong_direct",
                        help="comma-separated: strong_direct, discrete_expert, heuristic, RL, or a rival style")
    parser.add_argument("--checkpoint", help="V5 checkpoint used by the RL candidate")
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu",
                        help="policy inference device only; the established game engine remains CPU")
    parser.add_argument("--csv", dest="csv_path", help="optional per-game CSV output path")
    parser.add_argument("--progress-every", type=int, default=10)
    args = parser.parse_args()
    candidates = tuple(name.strip() for name in args.candidates.split(",") if name.strip())
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA requested for policy inference but torch.cuda.is_available() is false")
    try:
        run_benchmark(
            episodes=args.episodes,
            seed=args.seed,
            playing_ticks=args.playing_ticks,
            candidates=candidates,
            checkpoint=args.checkpoint,
            device=args.device,
            csv_path=args.csv_path,
            progress_every=args.progress_every,
        )
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
