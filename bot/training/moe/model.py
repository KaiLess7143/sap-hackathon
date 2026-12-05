"""Context encoder + router + mixture of frozen/trainable experts (openspec/changes/add-moe-router)."""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from .. import interface
from ..checkpoint import v6_payload, validate_v6
from ..experts.policy import ExpertPolicy

D = 128
_START, _OFF = {}, 0
for _kind in interface.TOKEN_TYPES:  # token order is fixed by TOKEN_TYPES / TOKEN_COUNTS
    _START[_kind] = _OFF
    _OFF += interface.TOKEN_COUNTS[_kind]
STORE0, RIVAL0 = _START["store"], _START["rival"]
N_RIVAL = interface.MAX_RIVALS


class ContextEncoder(nn.Module):
    def __init__(self, d: int = D, layers: int = 2, heads: int = 4):
        super().__init__()
        self.proj = nn.Linear(interface.TOKEN_DIM, d)
        layer = nn.TransformerEncoderLayer(d, heads, 4 * d, dropout=0.0, batch_first=True, norm_first=True)
        self.blocks = nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d)
        self.query = nn.Parameter(torch.randn(d) / d ** 0.5)

    def forward(self, tokens: torch.Tensor, token_mask: torch.Tensor):
        """tokens [B, T, TOKEN_DIM], token_mask [B, T] True = real. Returns (context [B, d], per-token [B, T, d])."""
        h = self.norm(self.blocks(self.proj(tokens), src_key_padding_mask=~token_mask))
        scores = (h @ self.query).masked_fill(~token_mask, float("-inf"))
        return (scores.softmax(-1).unsqueeze(-1) * h).sum(1), h


class Router(nn.Module):
    def __init__(self, k: int, d: int = D, temperature: float = 1.0):
        super().__init__()
        self.linear, self.temperature = nn.Linear(d, k), temperature

    def forward(self, context: torch.Tensor):
        logits = self.linear(context)
        return logits, (logits / self.temperature).softmax(-1)


class MoEPolicy(nn.Module):
    def __init__(self, experts: list[ExpertPolicy], names: list[str], freeze_experts: bool = True,
                 temperature: float = 1.0, num_styles: int = 16, num_event_kinds: int = 8):
        super().__init__()
        assert len(experts) == len(names) and 2 <= len(experts) <= 16
        self.names = list(names)
        self.cfg = {"temperature": temperature, "num_styles": num_styles, "num_event_kinds": num_event_kinds,
                    "hidden": experts[0].hidden}
        self.experts = nn.ModuleList(experts)
        self.encoder = ContextEncoder()
        self.router = Router(len(experts), temperature=temperature)
        self.event_kind = nn.Linear(D, num_event_kinds)
        self.event_value = nn.Linear(D, 1)
        self.style = nn.Linear(D, num_styles)
        self.win = nn.Sequential(nn.Linear(D + 1, 64), nn.ReLU(), nn.Linear(64, 1))
        self.set_experts_frozen(freeze_experts)

    def set_experts_frozen(self, frozen: bool = True) -> None:
        for p in self.experts.parameters():
            p.requires_grad_(not frozen)

    def freeze_experts(self):
        self.set_experts_frozen(True)

    def unfreeze_experts(self):
        self.set_experts_frozen(False)

    def forward(self, flat, slot, tokens, token_mask, masks: dict[str, torch.Tensor], weights=None,
                store_idx=None, bid=None) -> dict:
        """`masks`: bool [B, n] per head to mix (absent heads are skipped). `weights` [B, K] overrides the router.
        `store_idx` [B] long and `bid` [B] float enable the P(win) logit.
        Returns log_probs {head: [B, n]} of the mixture, weights, router_logits, aux, value [B]."""
        context, h = self.encoder(tokens, token_mask)
        router_logits, w = self.router(context)
        if weights is not None:
            w = weights
        outs = [e(flat, slot) for e in self.experts]
        logw = w.clamp_min(1e-12).log()
        log_probs = {}
        for head, mask in masks.items():
            lp = torch.stack([F.log_softmax(ExpertPolicy.masked_logits(o[head], mask), -1) for o in outs], 1)
            log_probs[head] = torch.logsumexp(logw.unsqueeze(-1) + lp, 1)
        riv = h[:, RIVAL0:RIVAL0 + N_RIVAL]
        aux = {"event_kind": self.event_kind(riv), "event_value": self.event_value(riv).squeeze(-1),
               "style": self.style(riv)}
        if store_idx is not None:
            tok = h[torch.arange(h.shape[0]), STORE0 + store_idx]
            aux["win"] = self.win(torch.cat([tok, bid.unsqueeze(-1)], -1)).squeeze(-1)
        return {"log_probs": log_probs, "weights": w, "router_logits": router_logits, "aux": aux,
                "value": (w * torch.stack([o["value"] for o in outs], 1)).sum(1)}

    def to_payload(self, optimizer_state=None, update=0, config=None, extra=None) -> dict:
        return v6_payload(self.state_dict(), optimizer_state, update, config or {}, kind="moe",
                          extra={"experts": self.names, **self.cfg, **(extra or {})})

    @classmethod
    def from_checkpoint(cls, path_or_state, freeze_experts: bool = True) -> "MoEPolicy":
        state = path_or_state if isinstance(path_or_state, dict) else torch.load(path_or_state, map_location="cpu")
        validate_v6(state)
        if state.get("kind") != "moe":
            raise ValueError(f"checkpoint kind {state.get('kind')!r} is not 'moe'")
        x = state["extra"]
        policy = cls([ExpertPolicy(x["hidden"]) for _ in x["experts"]], x["experts"], freeze_experts,
                     **{k: x[k] for k in ("temperature", "num_styles", "num_event_kinds")})
        policy.load_state_dict(state["model"])
        return policy
