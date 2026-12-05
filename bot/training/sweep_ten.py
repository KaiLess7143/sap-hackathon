"""Coarse crowded-lobby search for an economic expert worth imitating."""
from __future__ import annotations

import argparse
import itertools
import random

import yaml

from .compare import DEFAULT_RIVAL_STYLES, run_episode
from .simulator.heuristic_bot import VARIED_CONFIGS
from .simulator.map_loader import load_map
from .simulator.rival_styles import AdaptiveBot


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="bot/training/configs/gpu_twenty_player.yaml")
    parser.add_argument("--episodes", type=int, default=12)
    parser.add_argument("--seed", type=int, default=20261300)
    args = parser.parse_args()
    with open(args.config) as file:
        game = yaml.safe_load(file)["game"]
    if game["num_opponents"] < 19:
        parser.error("sweep requires at least twenty player teams")
    game_map = load_map(game.get("map_path"))
    rivals = [DEFAULT_RIVAL_STYLES[i % len(DEFAULT_RIVAL_STYLES)]
              for i in range(game["num_opponents"])]
    results = []
    for price, quantity, multi_cap, single_cap in itertools.product(
            (32, 38, 44), (75, 100, 150, 225), (10_000, 30_000), (2_000, 6_000)):
        scores = []
        for episode in range(args.episodes):
            seed = args.seed + episode
            rng = random.Random(seed)
            configs = [rng.choice(VARIED_CONFIGS) for _ in rivals]
            scores.append(run_episode(
                game_map, game, seed, configs,
                AdaptiveBot(0, price, quantity, multi_cap, single_cap),
                rival_styles=rivals, learner_seat=episode % (len(rivals) + 1)))
        mean_worth = sum(row[0] for row in scores) / len(scores)
        mean_rank = sum(row[1] for row in scores) / len(scores)
        qualified = sum(row[2] for row in scores)
        results.append((qualified, mean_worth, mean_rank,
                        price, quantity, multi_cap, single_cap))
    results.sort(key=lambda row: (row[0], row[1]), reverse=True)
    print(f"{len(rivals) + 1}-player sweep: {len(results)} parameter sets x {args.episodes} seeds; "
          f"seeds {args.seed}..{args.seed + args.episodes - 1}")
    for row in results[:12]:
        qualified, worth, rank, price, qty, multi, single = row
        print(f"qualified {qualified}/{args.episodes}, mean net worth {worth:.1f}, "
              f"rank {rank:.2f}/{len(rivals) + 1}, price {price}, qty {qty}, "
              f"multi cap {multi}, single cap {single}")


if __name__ == "__main__":
    main()
