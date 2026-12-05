"""Initialize the policy from a profitable discrete expert before PPO."""
from __future__ import annotations

import argparse
import random
from pathlib import Path

import torch
import torch.nn.functional as F
import yaml

from .checkpoint import checkpoint_payload
from .env import ActionSpaceSizes, SpiceRushEnv, AUCTION
from .expert import expert_action
from .policy import AUCTION_HEADS, PLAYING_HEADS, SpiceRushPolicy
from .simulator.heuristic_bot import HeuristicBot, VARIED_CONFIGS
from .simulator.strong_bot import StrongBot
from .simulator.rival_styles import AdaptiveBot, MultiSupplier
from .simulator.map_loader import load_map
from .simulator.rules import GameRules


def collect_examples(config: dict, episodes: int, seed: int):
    game = config["game"]
    game_map = load_map(game.get("map_path"))
    rng = random.Random(seed)
    observations, auction_labels, playing_labels, phases, owned_counts = [], [], [], [], []
    worths = []
    for ep in range(episodes):
        demonstration_rivals = game.get("demonstration_rivals")
        if demonstration_rivals and len(demonstration_rivals) != game["num_opponents"]:
            raise ValueError("demonstration_rivals must have one entry per opponent")
        if demonstration_rivals and any(style not in ("strong", "heuristic", "adaptive", "multi_supplier")
                                      for style in demonstration_rivals):
            raise ValueError("demonstration_rivals supports strong, heuristic, adaptive and multi_supplier styles")
        seat_styles = list(demonstration_rivals) if demonstration_rivals else []
        if game.get("shuffle_demonstration_rivals", False):
            rng.shuffle(seat_styles)
        opponents = [StrongBot(i + 1) if seat_styles and seat_styles[i] == "strong"
                     else AdaptiveBot(i + 1) if seat_styles and seat_styles[i] == "adaptive"
                     else MultiSupplier(i + 1) if seat_styles and seat_styles[i] == "multi_supplier"
                     else HeuristicBot(i + 1, rng.choice(VARIED_CONFIGS))
                     for i in range(game["num_opponents"])]
        env = SpiceRushEnv(game_map, opponents, game["starting_balance"],
                           game["playing_ticks"], seed=rng.randrange(1 << 30),
                           rules=GameRules(**game.get("rules", {})),
                           auction_decision_ms=game.get("auction_decision_ms", 500))
        obs = env.reset()
        done = False
        while not done:
            auction = env.engine.phase == AUCTION
            action = expert_action(env.engine)
            observations.append(obs)
            phases.append(auction)
            owned_counts.append(len(env.engine.teams[0].owned_stores))
            auction_labels.append([action.get(name, 0) for name in AUCTION_HEADS])
            playing_labels.append([[slot[name] for name in PLAYING_HEADS]
                                   for slot in action.get("playing", [{name: 0 for name in PLAYING_HEADS}] * 2)])
            obs, _, done, info = env.step(action)
        worths.append(info["net_worth"])
    return game_map, (observations, auction_labels, playing_labels, phases, owned_counts), worths


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="bot/training/configs/gpu_probe.yaml")
    parser.add_argument("--episodes", type=int, default=200)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--output", default="bot/training/checkpoints/expert_pretrain.pt")
    args = parser.parse_args()
    with open(args.config) as f:
        cfg = yaml.safe_load(f)
    game_map, data, worths = collect_examples(cfg, args.episodes, args.seed)
    print(f"expert demonstrations: {len(worths)} games, mean net worth {sum(worths)/len(worths):.1f}", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(args.seed)
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    policy = SpiceRushPolicy(sizes).to(device)
    optimizer = torch.optim.Adam(policy.parameters(), lr=3e-4)
    obs = torch.tensor(data[0], dtype=torch.float32, device=device)
    auction = torch.tensor(data[1], dtype=torch.long, device=device)
    playing = torch.tensor(data[2], dtype=torch.long, device=device)
    is_auction = torch.tensor(data[3], dtype=torch.bool, device=device)
    owned = torch.tensor(data[4], dtype=torch.long, device=device)
    batch_size = 512
    for epoch in range(args.epochs):
        losses = []
        for idx in torch.randperm(len(obs), device=device).split(batch_size):
            out = policy(obs[idx])
            auction_rows = is_auction[idx]
            terms = []
            if auction_rows.any():
                a = auction[idx][auction_rows]
                logits = out.logits
                participate_loss = F.cross_entropy(logits["participate"][auction_rows], a[:, 1],
                                                    weight=torch.tensor([1., 10.], device=device))
                terms.append(participate_loss)
                bids = a[:, 1] == 1
                if bids.any():
                    terms.append(F.cross_entropy(logits["auction_store"][auction_rows][bids], a[bids, 0]))
                    terms.append(F.cross_entropy(logits["bid_bucket"][auction_rows][bids], a[bids, 2]))
            play_rows = ~auction_rows
            if play_rows.any():
                p = playing[idx][play_rows]
                slot_active = torch.arange(2, device=device)[None, :] < owned[idx][play_rows, None]
                logits = out.logits
                if slot_active.any():
                    terms.append(F.cross_entropy(logits["price_bucket"][play_rows][slot_active],
                                                 p[:, :, 0][slot_active]))
                    terms.append(F.cross_entropy(logits["contract_action"][play_rows][slot_active],
                                                 p[:, :, 1][slot_active]))
                    signs = slot_active & (p[:, :, 1] == 1)
                    if signs.any():
                        for head, col in (("supplier", 2), ("qty_bucket", 3),
                                          ("markup_bucket", 4), ("duration_bucket", 5)):
                            terms.append(F.cross_entropy(logits[head][play_rows][signs], p[:, :, col][signs]))
            loss = sum(terms)
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(loss.detach())
        print(f"epoch {epoch + 1:3d} | imitation loss {torch.stack(losses).mean().item():.4f}", flush=True)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    torch.save(checkpoint_payload(policy, optimizer, -1, cfg, game_map), output)
    print(f"saved {output}", flush=True)


if __name__ == "__main__":
    main()
