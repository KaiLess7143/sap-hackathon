"""Paired-seed policy versus a strong fixed strategy on the calibrated simulator."""
from __future__ import annotations

import argparse
import random

import torch

from .checkpoint import validate_checkpoint
from .env import ActionSpaceSizes, apply_playing_action, bid_from_auction_action, encode_observation
from .expert import expert_action
from .policy import SpiceRushPolicy, sample_action
from .simulator.engine import AUCTION, PLAYING, Engine
from .simulator.heuristic_bot import HeuristicBot, VARIED_CONFIGS
from .simulator.map_loader import load_map
from .simulator.rules import GameRules
from .simulator.strong_bot import StrongBot


class PolicyBot:
    def __init__(self, team_id: int, policy: SpiceRushPolicy, device: str):
        self.team_id, self.policy, self.device = team_id, policy, device

    @torch.no_grad()
    def _act(self, engine: Engine, phase: str) -> dict:
        obs = torch.tensor([encode_observation(engine, self.team_id)], dtype=torch.float32,
                           device=self.device)
        return sample_action(self.policy(obs), phase)[0]

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        a = self._act(engine, AUCTION)
        sid = a["auction_store"]
        return sid, bid_from_auction_action(engine, self.team_id, a["participate"], a["bid_bucket"], sid)

    def act_playing(self, engine: Engine) -> None:
        a = self._act(engine, PLAYING)
        for sid, sub in zip(sorted(engine.teams[self.team_id].owned_stores), a["playing"]):
            apply_playing_action(engine, self.team_id, sid, sub)


class ExpertBot:
    def __init__(self, team_id: int = 0):
        self.team_id = team_id

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        a = expert_action(engine, self.team_id)
        sid = a["auction_store"]
        return sid, bid_from_auction_action(engine, self.team_id, a["participate"], a["bid_bucket"], sid)

    def act_playing(self, engine: Engine) -> None:
        a = expert_action(engine, self.team_id)
        for sid, sub in zip(sorted(engine.teams[self.team_id].owned_stores), a["playing"]):
            apply_playing_action(engine, self.team_id, sid, sub)


def run_episode(game_map, game_cfg: dict, seed: int, rival_configs: list,
                learner, strong_rivals: int = 0) -> tuple[float, int, bool]:
    rng = random.Random(seed)
    opponents = [StrongBot(i + 1) if i < strong_rivals else HeuristicBot(i + 1, cfg)
                 for i, cfg in enumerate(rival_configs)]
    engine = Engine(game_map, list(range(len(opponents) + 1)),
                    starting_balance=game_cfg["starting_balance"],
                    playing_ticks=game_cfg["playing_ticks"], rng=rng,
                    rules=GameRules(**game_cfg.get("rules", {})))
    controllers = [learner] + opponents
    while engine.phase == AUCTION:
        requests = []
        for controller in controllers:
            if hasattr(controller, "decide_auction"):
                sid, amount = controller.decide_auction(engine)
            else:
                auction = rng.choice(engine.open_rounds)
                sid = auction.store_id
                amount = controller.decide_bid(engine, sid)
            auction = engine.round_for_store(sid)
            if auction:
                requests.append((controller.team_id, auction.id, amount))
        rng.shuffle(requests)
        for team_id, auction_id, amount in requests:
            if amount is not None:
                engine.submit_bid(team_id, auction_id, amount)
        engine.advance_auction(game_cfg.get("auction_decision_ms", 500))
    while engine.phase == PLAYING:
        order = controllers[:]
        rng.shuffle(order)
        for controller in order:
            controller.act_playing(engine)
        engine.step_tick()
    worth = engine.net_worth(0)
    rank = 1 + sum(engine.net_worth(t) >= worth for t in engine.teams if t != 0)
    return worth, rank, engine.classification(0) is None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--episodes", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--policy-only", action="store_true")
    parser.add_argument("--strong-rivals", type=int, default=0, choices=range(4))
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    state = torch.load(args.checkpoint, map_location=device)
    validate_checkpoint(state)
    game_cfg = state["config"]["game"]
    game_map = load_map(game_cfg.get("map_path"))
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    validate_checkpoint(state, sizes=sizes, game_map=game_map)
    policy = SpiceRushPolicy(sizes).to(device)
    policy.load_state_dict(state["policy"])
    policy.eval()
    candidates = (("RL", lambda: PolicyBot(0, policy, device)),
                  ("discrete_expert", lambda: ExpertBot(0)),
                  ("strong_direct", lambda: StrongBot(0)))
    for label, factory in candidates[:1] if args.policy_only else candidates:
        results = []
        for ep in range(args.episodes):
            opponent_rng = random.Random(args.seed + ep)
            configs = [opponent_rng.choice(VARIED_CONFIGS) for _ in range(3)]
            torch.manual_seed(args.seed + ep)
            results.append(run_episode(game_map, game_cfg, args.seed + ep, configs, factory(),
                                       args.strong_rivals))
        mean_worth = sum(r[0] for r in results) / len(results)
        mean_rank = sum(r[1] for r in results) / len(results)
        qualified = sum(r[2] for r in results)
        print(f"{label}: mean net worth {mean_worth:.1f}, mean rank {mean_rank:.2f}/4, "
              f"qualified {qualified}/{len(results)}")


if __name__ == "__main__":
    main()
