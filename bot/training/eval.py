"""python -m bot.training.eval --checkpoint bot/training/checkpoints/latest.pt [--episodes 50]

Plays the trained policy against the varied heuristic bots (no self-play
snapshots, no random baseline — the clearest signal of real skill) and
reports mean final net worth and rank among its opponents. This is the
simulator-only check; PLAN.md §7 step 6 (verifying against the real server
via run-match.sh) is a separate, manual step.
"""
from __future__ import annotations

import argparse
import random
import statistics

import torch

from .compare import PolicyBot, run_episode
from .env import ActionSpaceSizes, MAX_RIVALS
from .policy import SpiceRushPolicy
from .simulator.heuristic_bot import VARIED_CONFIGS
from .simulator.map_loader import load_map
from .checkpoint import validate_checkpoint


def main() -> None:
    torch.set_num_threads(1)
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--episodes", type=int, default=50)
    parser.add_argument("--num-opponents", type=int, default=19)
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--playing-ticks", type=int, default=None)
    args = parser.parse_args()
    if not 19 <= args.num_opponents <= MAX_RIVALS:
        parser.error("strategic evaluation requires 19 opponents (20 players)")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    state = torch.load(args.checkpoint, map_location=device)
    validate_checkpoint(state)
    game_cfg = state["config"]["game"]
    game_map = load_map(game_cfg.get("map_path"))
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    policy = SpiceRushPolicy(sizes).to(device)
    validate_checkpoint(state, sizes=sizes, game_map=game_map)
    policy.load_state_dict(state["policy"])
    policy.eval()

    game_cfg = dict(game_cfg)
    if args.playing_ticks is not None:
        game_cfg["playing_ticks"] = args.playing_ticks
    ranks, net_worths, qualified = [], [], []
    for ep in range(args.episodes):
        seed = args.seed + ep
        rng = random.Random(seed)
        configs = [rng.choice(VARIED_CONFIGS) for _ in range(args.num_opponents)]
        torch.manual_seed(seed)
        learner_nw, rank, has_store = run_episode(
            game_map, game_cfg, seed, configs, PolicyBot(0, policy, device),
            learner_seat=ep % (args.num_opponents + 1))
        qualified.append(has_store)
        ranks.append(rank)
        net_worths.append(learner_nw)
        print(f"episode {ep:3d} | net_worth {learner_nw:10.1f} | rank {rank}/{args.num_opponents + 1}")

    print(f"\nmean net_worth: {sum(net_worths) / len(net_worths):.1f}")
    print(f"std net_worth:  {statistics.pstdev(net_worths):.1f}")
    print(f"qualified: {sum(qualified)}/{len(qualified)}")
    print(f"mean rank:      {sum(ranks) / len(ranks):.2f} / {args.num_opponents + 1}")


if __name__ == "__main__":
    main()
