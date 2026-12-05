"""Entrypoint: python -m bot.training.train [--config path/to.yaml]

Runs PPO self-play training (PLAN.md §7 steps 4-5). Safe to Ctrl+C and
resume — pass --resume path/to/checkpoint.pt to continue from a saved
policy+optimizer state instead of starting fresh.
"""
from __future__ import annotations

import argparse
import csv
import random
import time
from pathlib import Path

import torch
import yaml

from .env import SpiceRushEnv
from .league import League
from .policy import ActionSpaceSizes, SpiceRushPolicy
from .ppo import PPOConfig, collect_rollout, ppo_update
from .simulator.map_loader import load_map
from .simulator.rules import GameRules
from .checkpoint import checkpoint_payload, validate_checkpoint


def build_envs(game_map, league: League, cfg: dict, policy: SpiceRushPolicy, rng: random.Random):
    envs = []
    for _ in range(cfg["ppo"]["num_envs"]):
        opponents = league.sample_opponents(cfg["game"]["num_opponents"], rng=rng, current_policy=policy)
        envs.append(SpiceRushEnv(
            game_map, opponents,
            starting_balance=cfg["game"]["starting_balance"],
            playing_ticks=cfg["game"]["playing_ticks"],
            seed=rng.randrange(1 << 30),
            rules=GameRules(**cfg["game"].get("rules", {})),
            auction_decision_ms=cfg["game"].get("auction_decision_ms", 500),
        ))
    return envs


def main() -> None:
    # League snapshots make thousands of tiny CPU forward passes per update;
    # four intra-op threads cost more scheduling than the work itself.
    torch.set_num_threads(1)
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(Path(__file__).parent / "configs" / "default.yaml"))
    parser.add_argument("--resume", default=None)
    parser.add_argument("--init-policy", default=None,
                        help="Initialize policy weights from a compatible checkpoint, with a fresh optimizer/run")
    parser.add_argument("--opponent-checkpoint", action="append", default=[],
                        help="Seed the self-play league with a compatible frozen policy; may be repeated")
    args = parser.parse_args()

    with open(args.config) as f:
        cfg = yaml.safe_load(f)

    device = cfg["train"]["device"] if torch.cuda.is_available() or cfg["train"]["device"] == "cpu" else "cpu"
    if device != cfg["train"]["device"]:
        print(f"CUDA not available, falling back to cpu (config asked for {cfg['train']['device']!r})")

    rng = random.Random(cfg["train"]["seed"])
    torch.manual_seed(cfg["train"]["seed"])

    game_map = load_map(cfg["game"].get("map_path"))
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    policy = SpiceRushPolicy(sizes).to(device)
    optimizer = torch.optim.Adam(policy.parameters(), lr=cfg["ppo"]["learning_rate"])
    saved_opponent_snapshots = []

    if args.resume and args.init_policy:
        parser.error("--resume and --init-policy are mutually exclusive")
    if args.init_policy:
        state = torch.load(args.init_policy, map_location=device)
        validate_checkpoint(state, sizes=sizes, game_map=game_map)
        policy.load_state_dict(state["policy"])
        print(f"Initialized policy weights from {args.init_policy}; optimizer starts fresh")

    start_update = 0
    if args.resume:
        state = torch.load(args.resume, map_location=device)
        validate_checkpoint(state, cfg, sizes, game_map)
        policy.load_state_dict(state["policy"])
        optimizer.load_state_dict(state["optimizer"])
        saved_opponent_snapshots = state.get("opponent_snapshots", [])
        for group in optimizer.param_groups:
            group["lr"] = cfg["ppo"]["learning_rate"]
        start_update = state["update"] + 1
        print(f"Resumed from {args.resume} at update {start_update}")

    league = League(
        heuristic_weight=cfg["league"]["heuristic_weight"],
        self_play_weight=cfg["league"]["self_play_weight"],
        random_weight=cfg["league"]["random_weight"],
        strong_weight=cfg["league"].get("strong_weight", 0.0),
        adaptive_weight=cfg["league"].get("adaptive_weight", 0.0),
        multi_supplier_weight=cfg["league"].get("multi_supplier_weight", 0.0),
        dynamic_economist_weight=cfg["league"].get("dynamic_economist_weight", 0.0),
        fast_adaptive_weight=cfg["league"].get("fast_adaptive_weight", 0.0),
        conservative_weight=cfg["league"].get("conservative_weight", 0.0),
        zone_portfolio_weight=cfg["league"].get("zone_portfolio_weight", 0.0),
        max_snapshots=cfg["league"]["max_snapshots"],
        device=cfg["league"].get("device", device),
    )
    league.add_snapshot(policy)  # seed self-play with the untrained policy
    for snapshot in saved_opponent_snapshots:
        opponent = SpiceRushPolicy(sizes).to(league.device)
        opponent.load_state_dict(snapshot)
        opponent.eval()
        league.add_snapshot(opponent)
    for path in args.opponent_checkpoint:
        state = torch.load(path, map_location=device)
        validate_checkpoint(state, sizes=sizes, game_map=game_map)
        opponent = SpiceRushPolicy(sizes).to(league.device)
        opponent.load_state_dict(state["policy"])
        opponent.eval()
        league.add_snapshot(opponent)
        print(f"Added frozen self-play opponent {path}")

    ppo_cfg = PPOConfig(
        num_envs=cfg["ppo"]["num_envs"], learning_rate=cfg["ppo"]["learning_rate"],
        gamma=cfg["ppo"]["gamma"], gae_lambda=cfg["ppo"]["gae_lambda"], clip_eps=cfg["ppo"]["clip_eps"],
        value_coef=cfg["ppo"]["value_coef"], entropy_coef=cfg["ppo"]["entropy_coef"],
        epochs_per_update=cfg["ppo"]["epochs_per_update"], minibatch_size=cfg["ppo"]["minibatch_size"],
        max_grad_norm=cfg["ppo"]["max_grad_norm"], device=device,
        advantage_normalization=cfg["ppo"].get("advantage_normalization", "global"),
    )

    checkpoint_dir = Path(cfg["train"]["checkpoint_dir"])
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    progress_path = Path(cfg["train"].get("progress_csv", "svai/official-auction-training.csv"))
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    if not progress_path.exists():
        with progress_path.open("w", newline="", encoding="utf-8") as progress_file:
            writer = csv.DictWriter(progress_file, fieldnames=[
                "update", "elapsed_seconds", "mean_net_worth", "std_net_worth",
                "qualification_rate", "policy_loss", "value_loss", "entropy",
                "rollout_steps", "num_envs", "auction_round_ms", "decision_interval_ms"])
            writer.writeheader()

    for update in range(start_update, cfg["train"]["total_updates"]):
        t0 = time.time()
        envs = build_envs(game_map, league, cfg, policy, rng)
        rollout = collect_rollout(envs, policy, device)
        stats = ppo_update(policy, optimizer, rollout, ppo_cfg)
        elapsed = time.time() - t0

        if update % cfg["train"]["log_every_n_updates"] == 0:
            mean_net_worth = sum(rollout.net_worths) / len(rollout.net_worths)
            std_net_worth = (sum((x - mean_net_worth) ** 2 for x in rollout.net_worths) /
                             max(1, len(rollout.net_worths))) ** 0.5
            qualification_rate = sum(rollout.qualified) / max(1, len(rollout.qualified))
            print(
                f"update {update:5d} | {elapsed:6.1f}s | mean_final_net_worth {mean_net_worth:10.1f} "
                f"| policy_loss {stats['policy_loss']:.4f} | value_loss {stats['value_loss']:.4f} "
                f"| entropy {stats['entropy']:.4f}"
            )
            with progress_path.open("a", newline="", encoding="utf-8") as progress_file:
                writer = csv.DictWriter(progress_file, fieldnames=[
                    "update", "elapsed_seconds", "mean_net_worth", "std_net_worth",
                    "qualification_rate", "policy_loss", "value_loss", "entropy",
                    "rollout_steps", "num_envs", "auction_round_ms", "decision_interval_ms"])
                writer.writerow({
                    "update": update, "elapsed_seconds": round(elapsed, 2),
                    "mean_net_worth": round(mean_net_worth, 2),
                    "std_net_worth": round(std_net_worth, 2),
                    "qualification_rate": round(qualification_rate, 4),
                    "policy_loss": round(stats["policy_loss"], 6),
                    "value_loss": round(stats["value_loss"], 6),
                    "entropy": round(stats["entropy"], 6),
                    "rollout_steps": int(rollout.rewards.shape[0]),
                    "num_envs": len(rollout.net_worths),
                    "auction_round_ms": cfg["game"]["rules"]["auction_round_duration_ms"],
                    "decision_interval_ms": cfg["game"].get("auction_decision_ms", 500),
                })

        if update % cfg["league"]["snapshot_every_n_updates"] == 0:
            league.add_snapshot(policy)

        if update % cfg["train"]["checkpoint_every_n_updates"] == 0 or update == cfg["train"]["total_updates"] - 1:
            path = checkpoint_dir / f"update_{update:06d}.pt"
            torch.save(checkpoint_payload(policy, optimizer, update, cfg, game_map,
                                          opponent_snapshots=league.snapshots), path)
            torch.save(checkpoint_payload(policy, optimizer, update, cfg, game_map,
                                          opponent_snapshots=league.snapshots),
                       checkpoint_dir / "latest.pt")


if __name__ == "__main__":
    main()
