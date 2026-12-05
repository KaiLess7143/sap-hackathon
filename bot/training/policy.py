"""Small PyTorch policy+value network (PLAN.md §4): a shared encoder over
the fixed observation vector (env.OBS_DIM), with one categorical head per
sub-action in env.py's action spaces, plus a scalar value head (critic).

Deliberately tiny (a few hundred thousand parameters) — this is meant to
run comfortably on a 4GB GPU with large batches, not to be a big model.
"""
from __future__ import annotations

from dataclasses import dataclass

import torch
import torch.nn as nn
from torch.distributions import Categorical

from .env import ActionSpaceSizes, OBS_DIM, MAX_STORES, STORE_FEATURES

MAX_STORE_SLOTS = 2  # encoder limit; GameRules may specify fewer owned stores


@dataclass
class PolicyOutput:
    logits: dict[str, torch.Tensor]  # head name -> [batch, num_options] (playing heads: [batch, slot, num_options])
    value: torch.Tensor  # [batch]


class SpiceRushPolicy(nn.Module):
    def __init__(self, sizes: ActionSpaceSizes | None = None, hidden: int = 256):
        super().__init__()
        self.sizes = sizes or ActionSpaceSizes()

        self.encoder = nn.Sequential(
            nn.Linear(OBS_DIM, hidden), nn.ReLU(),
            nn.Linear(hidden, hidden), nn.ReLU(),
        )

        # Auction heads.
        self.head_auction_store = nn.Linear(hidden, self.sizes.auction_store)
        self.head_participate = nn.Linear(hidden, self.sizes.participate)
        self.head_bid_bucket = nn.Linear(hidden, self.sizes.bid_bucket)

        # Playing heads — one set of weights shared across store slots; the
        # slot index is fed in as a one-hot appended to the encoder output,
        # so the same head can specialize per slot without separate weights.
        playing_in = hidden + MAX_STORE_SLOTS
        self.head_price_bucket = nn.Linear(playing_in, self.sizes.price_bucket)
        self.head_contract_action = nn.Linear(playing_in, self.sizes.contract_action)
        self.head_supplier = nn.Linear(playing_in, self.sizes.num_suppliers)
        self.head_qty_bucket = nn.Linear(playing_in, self.sizes.qty_bucket)
        self.head_markup_bucket = nn.Linear(playing_in, self.sizes.markup_bucket)
        self.head_duration_bucket = nn.Linear(playing_in, self.sizes.duration_bucket)

        self.head_value = nn.Linear(hidden, 1)

    def forward(self, obs: torch.Tensor) -> PolicyOutput:
        batch = obs.shape[0]
        h = self.encoder(obs)

        open_mask = obs[:, 6 + 6:6 + MAX_STORES * STORE_FEATURES:STORE_FEATURES] > 0
        # Auction heads are unused in PLAYING; keep one finite logit there.
        open_mask = open_mask.clone()
        open_mask[~open_mask.any(dim=1), 0] = True
        logits = {
            "auction_store": self.head_auction_store(h).masked_fill(~open_mask, -1e9),
            "participate": self.head_participate(h),
            "bid_bucket": self.head_bid_bucket(h),
        }

        slot_eye = torch.eye(MAX_STORE_SLOTS, device=obs.device, dtype=obs.dtype)
        price_logits, contract_logits, supplier_logits = [], [], []
        qty_logits, markup_logits, duration_logits = [], [], []
        for slot in range(MAX_STORE_SLOTS):
            slot_onehot = slot_eye[slot].unsqueeze(0).expand(batch, -1)
            h_slot = torch.cat([h, slot_onehot], dim=-1)
            price_logits.append(self.head_price_bucket(h_slot))
            contract_logits.append(self.head_contract_action(h_slot))
            supplier_logits.append(self.head_supplier(h_slot))
            qty_logits.append(self.head_qty_bucket(h_slot))
            markup_logits.append(self.head_markup_bucket(h_slot))
            duration_logits.append(self.head_duration_bucket(h_slot))

        logits["price_bucket"] = torch.stack(price_logits, dim=1)
        logits["contract_action"] = torch.stack(contract_logits, dim=1)
        logits["supplier"] = torch.stack(supplier_logits, dim=1)
        logits["qty_bucket"] = torch.stack(qty_logits, dim=1)
        logits["markup_bucket"] = torch.stack(markup_logits, dim=1)
        logits["duration_bucket"] = torch.stack(duration_logits, dim=1)

        # An untrained critic has very large regression targets after expert
        # imitation. Keep its gradient out of the shared actor encoder so it
        # cannot erase the profitable action representation during PPO.
        value = self.head_value(h.detach()).squeeze(-1)
        return PolicyOutput(logits=logits, value=value)


AUCTION_HEADS = ("auction_store", "participate", "bid_bucket")
PLAYING_HEADS = ("price_bucket", "contract_action", "supplier", "qty_bucket", "markup_bucket", "duration_bucket")


def sample_action(out: PolicyOutput, phase: str) -> tuple[dict, torch.Tensor]:
    """Samples one action dict (batch size 1) for the given phase, plus the
    summed log-prob of only the heads that phase actually uses."""
    action: dict = {}
    log_prob = torch.zeros(1, device=out.value.device)

    if phase == "AUCTION":
        for name in AUCTION_HEADS:
            dist = Categorical(logits=out.logits[name][0])
            sample = dist.sample()
            action[name] = int(sample.item())
            log_prob += dist.log_prob(sample)
    else:  # PLAYING
        action["playing"] = []
        for slot in range(MAX_STORE_SLOTS):
            sub = {}
            for name in PLAYING_HEADS:
                dist = Categorical(logits=out.logits[name][0, slot])
                sample = dist.sample()
                sub[name] = int(sample.item())
                log_prob += dist.log_prob(sample)
            action["playing"].append(sub)
    return action, log_prob


def _active_slots(obs: torch.Tensor) -> torch.Tensor:
    owned = obs[:, 6 + 1:6 + MAX_STORES * STORE_FEATURES:STORE_FEATURES].sum(dim=1)
    return torch.arange(MAX_STORE_SLOTS, device=obs.device)[None, :] < owned[:, None]


def sample_action_batch(out: PolicyOutput, phase: str, obs: torch.Tensor | None = None) -> tuple[list[dict], torch.Tensor]:
    """Like sample_action, but for a whole batch at once — used during
    rollout collection where every env in the batch is at the same phase
    (lockstep: AUCTION has a fixed number of rounds, PLAYING a fixed number
    of ticks, both configured identically across envs — see ppo.py)."""
    batch = out.value.shape[0]
    device = out.value.device
    log_prob = torch.zeros(batch, device=device)
    samples: dict[str, torch.Tensor] = {}
    if phase == "AUCTION":
        for name in AUCTION_HEADS:
            dist = Categorical(logits=out.logits[name])
            samples[name] = dist.sample()
            weight = samples["participate"] if name == "bid_bucket" else 1
            log_prob += dist.log_prob(samples[name]) * weight
        packed = torch.stack([samples[name] for name in AUCTION_HEADS], dim=1).cpu().tolist()
        actions = [dict(zip(AUCTION_HEADS, row)) for row in packed]
    else:
        active = _active_slots(obs) if obs is not None else torch.ones(batch, MAX_STORE_SLOTS, dtype=torch.bool, device=device)
        for name in PLAYING_HEADS:
            dist = Categorical(logits=out.logits[name])
            samples[name] = dist.sample()
            weight = active
            if name in ("supplier", "qty_bucket", "markup_bucket", "duration_bucket"):
                weight = active & (samples["contract_action"] == 1)
            log_prob += (dist.log_prob(samples[name]) * weight).sum(dim=1)
        packed = torch.stack([samples[name] for name in PLAYING_HEADS], dim=2).cpu().tolist()
        actions = [{"playing": [dict(zip(PLAYING_HEADS, slot)) for slot in row]} for row in packed]

    return actions, log_prob


def log_prob_of(out: PolicyOutput, phase_mask_auction: torch.Tensor, actions: list[dict],
                obs: torch.Tensor | None = None) -> tuple[torch.Tensor, torch.Tensor]:
    """Batched log-prob + entropy recomputation for PPO's update step.
    phase_mask_auction: bool tensor [batch], True where that timestep was an
    AUCTION decision (vs. PLAYING). actions: the list of action dicts that
    were actually taken (as returned by sample_action)."""
    batch = phase_mask_auction.shape[0]
    device = out.value.device
    total_log_prob = torch.zeros(batch, device=device)
    total_entropy = torch.zeros(batch, device=device)

    auction_rows = [a if "participate" in a else {name: 0 for name in AUCTION_HEADS} for a in actions]
    playing_rows = [a["playing"] if "playing" in a else [{name: 0 for name in PLAYING_HEADS}] * MAX_STORE_SLOTS for a in actions]
    auction_values = torch.tensor([[a[name] for name in AUCTION_HEADS] for a in auction_rows], device=device)
    playing_values = torch.tensor([[[slot[name] for name in PLAYING_HEADS] for slot in row]
                                   for row in playing_rows], device=device)
    active = _active_slots(obs) if obs is not None else torch.ones(batch, MAX_STORE_SLOTS, dtype=torch.bool, device=device)
    for j, name in enumerate(AUCTION_HEADS):
        dist = Categorical(logits=out.logits[name])
        weight = phase_mask_auction
        if name == "bid_bucket":
            weight = weight & (auction_values[:, 1] == 1)
        total_log_prob += dist.log_prob(auction_values[:, j]) * weight
        total_entropy += dist.entropy() * weight
    for j, name in enumerate(PLAYING_HEADS):
        dist = Categorical(logits=out.logits[name])
        weight = active & ~phase_mask_auction[:, None]
        if name in ("supplier", "qty_bucket", "markup_bucket", "duration_bucket"):
            weight = weight & (playing_values[:, :, 1] == 1)
        total_log_prob += (dist.log_prob(playing_values[:, :, j]) * weight).sum(dim=1)
        total_entropy += (dist.entropy() * weight).sum(dim=1)

    return total_log_prob, total_entropy
