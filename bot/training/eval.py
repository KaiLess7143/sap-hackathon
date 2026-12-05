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

import torch

from .env import SpiceRushEnv
from .policy import ActionSpaceSizes, SpiceRushPolicy
from .simulator.heuristic_bot import VARIED_CONFIGS, HeuristicBot
from .simulator.map_loader import load_map
from .simulator.rules import GameRules
from .checkpoint import validate_checkpoint


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--episodes", type=int, default=50)
    parser.add_argument("--num-opponents", type=int, default=3)
    parser.add_argument("--playing-ticks", type=int, default=None)
    args = parser.parse_args()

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

    rng = random.Random(123)
    ranks, net_worths, qualified = [], [], []
    torch.manual_seed(123)
    for ep in range(args.episodes):
        opponents = [
            HeuristicBot(i + 1, rng.choice(VARIED_CONFIGS)) for i in range(args.num_opponents)
        ]
        env = SpiceRushEnv(game_map, opponents, playing_ticks=args.playing_ticks or game_cfg["playing_ticks"],
                            starting_balance=game_cfg["starting_balance"],
                            rules=GameRules(**game_cfg.get("rules", {})),
                            auction_decision_ms=game_cfg.get("auction_decision_ms", 500),
                            seed=rng.randrange(1 << 30))
        obs = env.reset()
        done = False
        with torch.no_grad():
            while not done:
                from .env import AUCTION
                from .policy import sample_action

                obs_t = torch.tensor([obs], dtype=torch.float32, device=device)
                out = policy(obs_t)
                phase = "AUCTION" if env.engine.phase == AUCTION else "PLAYING"
                action, _log_prob = sample_action(out, phase)
                obs, _reward, done, _info = env.step(action)

        learner_nw = env.engine.net_worth(env.learner_id)
        all_nw = sorted(
            [env.engine.net_worth(t) for t in env.engine.teams], reverse=True,
        )
        rank = all_nw.index(learner_nw) + 1
        qualified.append(env.engine.classification(env.learner_id) is None)
        ranks.append(rank)
        net_worths.append(learner_nw)
        print(f"episode {ep:3d} | net_worth {learner_nw:10.1f} | rank {rank}/{args.num_opponents + 1}")

    print(f"\nmean net_worth: {sum(net_worths) / len(net_worths):.1f}")
    print(f"qualified: {sum(qualified)}/{len(qualified)}")
    print(f"mean rank:      {sum(ranks) / len(ranks):.2f} / {args.num_opponents + 1}")


if __name__ == "__main__":
    main()
