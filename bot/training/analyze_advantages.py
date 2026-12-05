"""Measure how a DNQ penalty changes PPO advantages in a 20-player rollout."""
from __future__ import annotations

import argparse
import random

import torch
import yaml

from .checkpoint import validate_checkpoint
from .env import ActionSpaceSizes, NO_STORE_PENALTY
from .league import League
from .policy import SpiceRushPolicy
from .ppo import collect_rollout, compute_gae, normalize_advantages_by_phase
from .simulator.map_loader import load_map
from .train import build_envs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--envs", type=int, default=16)
    parser.add_argument("--seed", type=int, default=20262200)
    args = parser.parse_args()
    if args.envs < 2:
        parser.error("--envs must be at least 2")
    torch.set_num_threads(1)
    with open(args.config) as file:
        config = yaml.safe_load(file)
    config["ppo"]["num_envs"] = args.envs
    game_map = load_map(config["game"].get("map_path"))
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    state = torch.load(args.checkpoint, map_location="cpu")
    validate_checkpoint(state, sizes=sizes, game_map=game_map)
    if state["config"]["game"] != config["game"]:
        parser.error("checkpoint and analysis config must describe the same game")
    policy = SpiceRushPolicy(sizes)
    policy.load_state_dict(state["policy"])
    weights = config["league"]
    league = League(heuristic_weight=weights["heuristic_weight"],
                    strong_weight=weights.get("strong_weight", 0),
                    adaptive_weight=weights.get("adaptive_weight", 0),
                    multi_supplier_weight=weights.get("multi_supplier_weight", 0),
                    self_play_weight=weights["self_play_weight"],
                    random_weight=weights["random_weight"], device="cpu")
    league.add_snapshot(policy)
    torch.manual_seed(args.seed)
    envs = build_envs(game_map, league, config, policy, random.Random(args.seed))
    rollout = collect_rollout(envs, policy, "cpu")
    dnq = [i for i, env in enumerate(envs)
           if env.engine.classification(env.learner_id) in ("DNQ", "DNS")]
    qualified = [i for i in range(len(envs)) if i not in dnq]
    auction_end = rollout.phase_is_auction.index(False) - 1
    small_rewards = rollout.rewards.clone()
    small_rewards[auction_end, dnq] += NO_STORE_PENALTY - 3.0
    print(f"seed {args.seed}, episodes {args.envs}, learner DNQ {len(dnq)}, "
          f"auction transitions {auction_end + 1}, playing ticks {len(rollout.phase_is_auction) - auction_end - 1}")
    for label, rewards in (("penalty_300", rollout.rewards), ("penalty_3_counterfactual", small_rewards)):
        adv, _ = compute_gae(rewards, rollout.values, config["ppo"]["gamma"], config["ppo"]["gae_lambda"])
        std = adv.std()
        normalized = (adv - adv.mean()) / (std + 1e-8)
        if qualified:
            auction_abs = normalized[:auction_end + 1, qualified].abs().mean().item()
            playing_abs = normalized[auction_end + 1:, qualified].abs().mean().item()
        else:
            auction_abs = playing_abs = float("nan")
        print(f"{label}: raw_adv_std {std.item():.3f}, "
              f"qualified_auction_abs_normalized {auction_abs:.3f}, "
              f"qualified_playing_abs_normalized {playing_abs:.3f}")
        if label == "penalty_300" and qualified:
            by_phase = normalize_advantages_by_phase(adv, rollout.phase_is_auction)
            print(f"penalty_300_by_phase: qualified_auction_abs_normalized "
                  f"{by_phase[:auction_end + 1, qualified].abs().mean().item():.3f}, "
                  f"qualified_playing_abs_normalized "
                  f"{by_phase[auction_end + 1:, qualified].abs().mean().item():.3f}")


if __name__ == "__main__":
    main()
