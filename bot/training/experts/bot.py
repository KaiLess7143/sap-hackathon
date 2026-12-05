"""V6ExpertBot: plays an ExpertPolicy checkpoint through the v6 interface (openspec/changes/train-strategy-experts D7).

Not `compare.ExpertBot`, which is the v5 discrete teacher. Greedy (argmax over masked choices) by default;
`greedy=False` samples from a torch generator seeded with `seed`, so a run is deterministic either way.
"""
from __future__ import annotations

import torch

from bot.training import interface
from bot.training.experts.policy import ExpertPolicy, masked_logits


class V6ExpertBot:
    def __init__(self, checkpoint, team_id: int, greedy: bool = True, seed: int = 0):
        self.policy = checkpoint if isinstance(checkpoint, ExpertPolicy) else ExpertPolicy.from_checkpoint(checkpoint)
        self.policy.eval()
        self.team_id, self.greedy = team_id, greedy
        self.gen = torch.Generator().manual_seed(seed * 1000003 + team_id)

    def _pick(self, logits: torch.Tensor, mask: list[bool]) -> int:
        logits = masked_logits(logits, torch.tensor(mask))
        if self.greedy:
            return int(logits.argmax())
        return int(torch.multinomial(torch.softmax(logits, -1), 1, generator=self.gen))

    def _forward(self, engine, slot: list[float]) -> dict:
        flat = torch.tensor(interface.encode(engine, self.team_id).flat, dtype=torch.float32)
        with torch.no_grad():
            out = self.policy(flat[None], torch.tensor([slot]))
        return {k: v[0] for k, v in out.items()}

    def decide_auction(self, engine):
        store_mask = interface.auction_masks(engine, self.team_id)["store"]
        if not any(store_mask):
            return 0, None
        out = self._forward(engine, [0.0] * interface.MAX_SLOTS)
        sid = self._pick(out["store"], store_mask)
        choice = self._pick(out["bid"], interface.bid_mask(engine, self.team_id, sid))
        if choice == interface.BID_PASS:
            return sid, None
        return sid, interface.bid_amounts(engine, self.team_id, sid)[choice]

    def act_playing(self, engine) -> None:
        owned = sorted(engine.teams[self.team_id].owned_stores)[:interface.MAX_SLOTS]
        for i, sid in enumerate(owned):
            out = self._forward(engine, [float(i == j) for j in range(interface.MAX_SLOTS)])
            masks = interface.playing_masks(engine, self.team_id, sid)
            interface.apply_playing(engine, self.team_id, sid, {h: self._pick(out[h], masks[h]) for h in masks})
