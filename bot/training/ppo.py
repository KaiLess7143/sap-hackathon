"""PPO training loop (clipped surrogate + GAE), PLAN.md §4.

Rollout collection is lockstep across M parallel envs: AUCTION always has
a fixed number of timed windows for a shared map/ruleset and PLAYING has
`playing_ticks` ticks, so every env in a batch is at the same phase at the
same global step — this lets us batch the policy forward pass across the
whole batch at every decision point without any ragged-episode handling.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import torch
import torch.nn.functional as F

from .env import OBS_DIM, SpiceRushEnv
from .policy import PolicyOutput, SpiceRushPolicy, log_prob_of, sample_action_batch
from .simulator.engine import AUCTION


@dataclass
class PPOConfig:
    num_envs: int = 32
    learning_rate: float = 3e-4
    gamma: float = 0.999
    gae_lambda: float = 0.95
    clip_eps: float = 0.2
    value_coef: float = 0.5
    entropy_coef: float = 0.01
    epochs_per_update: int = 4
    minibatch_size: int = 256
    max_grad_norm: float = 0.5
    device: str = "cpu"
    advantage_normalization: str = "global"


@dataclass
class Rollout:
    obs: torch.Tensor  # [T, M, OBS_DIM]
    actions: list[list[dict]]  # [T][M]
    log_probs: torch.Tensor  # [T, M]
    values: torch.Tensor  # [T, M]
    rewards: torch.Tensor  # [T, M]
    phase_is_auction: list[bool]  # [T]
    net_worths: list[float] = field(default_factory=list)  # final net worth per env, for logging
    qualified: list[bool] = field(default_factory=list)


@torch.no_grad()
def collect_rollout(envs: list[SpiceRushEnv], policy: SpiceRushPolicy, device: str) -> Rollout:
    policy.eval()
    M = len(envs)
    obs_list = [env.reset() for env in envs]

    obs_steps, action_steps, log_prob_steps, value_steps, reward_steps = [], [], [], [], []
    phase_is_auction: list[bool] = []

    done = False
    while not done:
        phase = envs[0].engine.phase
        is_auction = phase == AUCTION
        obs_t = torch.tensor(obs_list, dtype=torch.float32, device=device)
        out: PolicyOutput = policy(obs_t)
        actions, log_prob = sample_action_batch(out, "AUCTION" if is_auction else "PLAYING", obs_t)

        reward_values = []
        next_obs = [None] * M
        done = False
        for i, env in enumerate(envs):
            o, r, d, _info = env.step(actions[i])
            next_obs[i] = o
            reward_values.append(r)
            done = d  # all envs are lockstep: same for every i

        obs_steps.append(obs_t)
        action_steps.append(actions)
        log_prob_steps.append(log_prob)
        value_steps.append(out.value)
        reward_steps.append(torch.tensor(reward_values, dtype=torch.float32, device=device))
        phase_is_auction.append(is_auction)
        obs_list = next_obs

    net_worths = [env.engine.net_worth(env.learner_id) for env in envs]
    qualified = [env.engine.classification(env.learner_id) is None for env in envs]
    return Rollout(
        obs=torch.stack(obs_steps), actions=action_steps,
        log_probs=torch.stack(log_prob_steps), values=torch.stack(value_steps),
        rewards=torch.stack(reward_steps), phase_is_auction=phase_is_auction,
        net_worths=net_worths, qualified=qualified,
    )


def compute_gae(rewards: torch.Tensor, values: torch.Tensor, gamma: float, lam: float) -> tuple[torch.Tensor, torch.Tensor]:
    """rewards, values: [T, M]. Bootstraps the last step with value 0 since
    every episode in this env always ends at FINISHED (true terminal)."""
    T, M = rewards.shape
    advantages = torch.zeros_like(rewards)
    last_gae = torch.zeros(M, device=rewards.device)
    next_value = torch.zeros(M, device=rewards.device)
    for t in reversed(range(T)):
        delta = rewards[t] + gamma * next_value - values[t]
        last_gae = delta + gamma * lam * last_gae
        advantages[t] = last_gae
        next_value = values[t]
    returns = advantages + values
    return advantages, returns


def normalize_advantages_by_phase(advantages: torch.Tensor,
                                  phase_is_auction: list[bool]) -> torch.Tensor:
    """Keep a large auction qualification penalty out of PLAYING's scale."""
    auction = torch.tensor(phase_is_auction, dtype=torch.bool, device=advantages.device)
    normalized = torch.empty_like(advantages)
    for mask in (auction, ~auction):
        values = advantages[mask]
        if values.numel():
            normalized[mask] = (values - values.mean()) / (values.std(unbiased=False) + 1e-8)
    return normalized


def ppo_update(policy: SpiceRushPolicy, optimizer: torch.optim.Optimizer, rollout: Rollout, cfg: PPOConfig) -> dict:
    policy.train()
    T, M = rollout.rewards.shape
    advantages, returns = compute_gae(rollout.rewards, rollout.values, cfg.gamma, cfg.gae_lambda)
    if cfg.advantage_normalization == "by_phase":
        advantages = normalize_advantages_by_phase(advantages, rollout.phase_is_auction)
    elif cfg.advantage_normalization == "global":
        advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)
    else:
        raise ValueError(f"Unknown advantage normalization: {cfg.advantage_normalization}")

    flat_obs = rollout.obs.reshape(T * M, OBS_DIM)
    flat_old_log_probs = rollout.log_probs.reshape(T * M)
    flat_advantages = advantages.reshape(T * M)
    flat_returns = returns.reshape(T * M)
    flat_actions = [rollout.actions[t][m] for t in range(T) for m in range(M)]
    flat_phase_auction = torch.tensor(
        [rollout.phase_is_auction[t] for t in range(T) for _ in range(M)], dtype=torch.bool,
    )

    n = T * M
    stats = {"policy_loss": 0.0, "value_loss": 0.0, "entropy": 0.0, "updates": 0}
    for _epoch in range(cfg.epochs_per_update):
        perm = torch.randperm(n)
        for start in range(0, n, cfg.minibatch_size):
            idx = perm[start:start + cfg.minibatch_size]
            obs_mb = flat_obs[idx].to(cfg.device)
            old_log_probs_mb = flat_old_log_probs[idx].to(cfg.device)
            advantages_mb = flat_advantages[idx].to(cfg.device)
            returns_mb = flat_returns[idx].to(cfg.device)
            phase_mask_mb = flat_phase_auction[idx].to(cfg.device)
            actions_mb = [flat_actions[i] for i in idx.tolist()]

            out = policy(obs_mb)
            new_log_probs, entropy = log_prob_of(out, phase_mask_mb, actions_mb, obs_mb)

            ratio = torch.exp(new_log_probs - old_log_probs_mb)
            surr1 = ratio * advantages_mb
            surr2 = torch.clamp(ratio, 1 - cfg.clip_eps, 1 + cfg.clip_eps) * advantages_mb
            policy_loss = -torch.min(surr1, surr2).mean()
            value_loss = F.mse_loss(out.value, returns_mb)
            entropy_bonus = entropy.mean()

            loss = policy_loss + cfg.value_coef * value_loss - cfg.entropy_coef * entropy_bonus

            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(policy.parameters(), cfg.max_grad_norm)
            optimizer.step()

            stats["policy_loss"] += policy_loss.item()
            stats["value_loss"] += value_loss.item()
            stats["entropy"] += entropy_bonus.item()
            stats["updates"] += 1

    for k in ("policy_loss", "value_loss", "entropy"):
        stats[k] /= max(1, stats["updates"])
    return stats
