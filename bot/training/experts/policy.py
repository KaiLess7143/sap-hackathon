"""v6 strategy expert: MLP over the flat observation plus a slot one-hot (openspec/changes/train-strategy-experts)."""
from __future__ import annotations

import torch
import torch.nn as nn
from torch.distributions import Categorical

from .. import interface
from ..checkpoint import v6_payload, validate_v6

NEG = -1e9


class ExpertPolicy(nn.Module):
    def __init__(self, hidden: int = 256):
        super().__init__()
        self.hidden = hidden
        self.trunk = nn.Sequential(nn.Linear(interface.FLAT_DIM + 2, hidden), nn.ReLU(),
                                   nn.Linear(hidden, hidden), nn.ReLU())
        self.heads = nn.ModuleDict({k: nn.Linear(hidden, n) for k, n in interface.HEADS.items()})
        self.value_head = nn.Linear(hidden, 1)
        # D6: raw flat in, normalised inside; identity until BC sets them. Not in state_dict (stored in extra).
        self.register_buffer("flat_mean", torch.zeros(interface.FLAT_DIM), persistent=False)
        self.register_buffer("flat_std", torch.ones(interface.FLAT_DIM), persistent=False)

    def set_normalisation(self, mean: torch.Tensor, std: torch.Tensor) -> None:
        self.flat_mean.copy_(mean)
        self.flat_std.copy_(std)

    @staticmethod
    def compute_normalisation(flat: torch.Tensor, eps: float = 1e-6) -> tuple[torch.Tensor, torch.Tensor]:
        """Per-feature mean/std of the BC training flats; (near-)constant features get std 1."""
        mean, std = flat.mean(0), flat.std(0, unbiased=False)
        return mean, torch.where(std < eps, torch.ones_like(std), std)

    def forward(self, flat: torch.Tensor, slot: torch.Tensor) -> dict[str, torch.Tensor]:
        h = self.trunk(torch.cat([(flat - self.flat_mean) / self.flat_std, slot], -1))
        out = {k: head(h) for k, head in self.heads.items()}
        out["value"] = self.value_head(h).squeeze(-1)
        return out

    @staticmethod
    def masked_logits(logits: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        return logits.masked_fill(~mask, NEG)

    @staticmethod
    def head_distribution(logits: torch.Tensor, mask: torch.Tensor) -> Categorical:
        return Categorical(logits=ExpertPolicy.masked_logits(logits, mask))

    def to_payload(self, optimizer_state=None, update=0, config=None, strategy="", extra=None) -> dict:
        return v6_payload(self.state_dict(), optimizer_state, update, config or {}, kind="expert",
                          extra={"strategy": strategy, "hidden": self.hidden, "flat_mean": self.flat_mean.tolist(),
                                 "flat_std": self.flat_std.tolist(), **(extra or {})})

    @classmethod
    def from_checkpoint(cls, path_or_state) -> "ExpertPolicy":
        state = path_or_state if isinstance(path_or_state, dict) else torch.load(path_or_state, map_location="cpu")
        validate_v6(state)
        if state.get("kind") != "expert":
            raise ValueError(f"checkpoint kind {state.get('kind')!r} is not 'expert'")
        policy = cls(state["extra"].get("hidden", 256))
        policy.load_state_dict(state["model"])
        if "flat_mean" in state["extra"]:
            policy.set_normalisation(torch.tensor(state["extra"]["flat_mean"]), torch.tensor(state["extra"]["flat_std"]))
        return policy


masked_logits = ExpertPolicy.masked_logits
head_distribution = ExpertPolicy.head_distribution
