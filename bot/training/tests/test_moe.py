import random
import unittest

import torch

from bot.training import interface
from bot.training.experts.policy import ExpertPolicy
from bot.training.moe import losses
from bot.training.moe.model import MoEPolicy
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rules import GameRules

K, B = 3, 4


def batch():
    obs = []
    for seed in range(B):
        e = Engine(load_map(), list(range(20)), starting_balance=100000, playing_ticks=50,
                   rng=random.Random(seed), rules=GameRules(auction_round_duration_ms=10000))
        obs.append(interface.encode(e, 0))
    flat = torch.tensor([o.flat for o in obs])
    tokens = torch.tensor([o.tokens for o in obs])
    mask = torch.tensor([o.token_mask for o in obs])
    slot = torch.zeros(B, 2)
    masks = {h: torch.ones(B, n, dtype=torch.bool) for h, n in interface.HEADS.items()}
    masks["store"][:, 5:] = False  # padded/illegal choices
    masks["bid"][:, 3] = False
    return flat, slot, tokens, mask, masks


def make(freeze=True):
    torch.manual_seed(0)
    return MoEPolicy([ExpertPolicy(32) for _ in range(K)], ["a", "b", "c"], freeze).eval()


class MoETests(unittest.TestCase):
    def test_one_hot_router_reproduces_expert(self):
        m, (flat, slot, tokens, mask, masks) = make(), batch()
        for k in range(K):
            w = torch.zeros(B, K)
            w[:, k] = 1
            out = m(flat, slot, tokens, mask, masks, weights=w)
            ex = m.experts[k](flat, slot)
            for head, lp in out["log_probs"].items():
                ref = ExpertPolicy.head_distribution(ex[head], masks[head]).logits
                self.assertTrue(torch.allclose(lp.exp(), ref.exp(), atol=1e-5), (k, head))
            self.assertTrue(torch.allclose(out["value"], ex["value"], atol=1e-6))

    def test_masked_choices_have_zero_probability(self):
        m, (flat, slot, tokens, mask, masks) = make(), batch()
        out = m(flat, slot, tokens, mask, masks)
        for head, lp in out["log_probs"].items():
            self.assertTrue((lp.exp()[~masks[head]] == 0).all(), head)
            self.assertTrue(torch.allclose(lp.exp().sum(-1), torch.ones(B), atol=1e-5), head)

    def test_padding_ignored(self):
        m, (flat, slot, tokens, mask, masks) = make(), batch()
        w = m(flat, slot, tokens, mask, masks)["weights"]
        noisy = tokens.clone()
        noisy[~mask] = torch.randn(int((~mask).sum()), interface.TOKEN_DIM)
        self.assertTrue(torch.allclose(w, m(flat, slot, noisy, mask, masks)["weights"], atol=1e-6))

    def test_frozen_experts_no_grad(self):
        m, (flat, slot, tokens, mask, masks) = make(freeze=True), batch()
        m.train()
        out = m(flat, slot, tokens, mask, masks, store_idx=torch.zeros(B, dtype=torch.long), bid=torch.ones(B))
        loss = out["log_probs"]["store"][:, 0].sum() + out["value"].sum() + out["aux"]["win"].sum() \
            + losses.load_balance_loss(out["weights"])
        loss.backward()
        self.assertTrue(all(p.grad is None for p in m.experts.parameters()))
        self.assertTrue(all(p.grad is not None for p in m.router.parameters()))
        self.assertTrue(all(p.grad is not None for p in m.encoder.parameters()))
        m.unfreeze_experts()
        self.assertTrue(all(p.requires_grad for p in m.experts.parameters()))

    def test_save_load_round_trip(self):
        m, (flat, slot, tokens, mask, masks) = make(), batch()
        state = m.to_payload()
        self.assertEqual((state["kind"], state["extra"]["experts"]), ("moe", ["a", "b", "c"]))
        m2 = MoEPolicy.from_checkpoint(state).eval()
        a, b = m(flat, slot, tokens, mask, masks), m2(flat, slot, tokens, mask, masks)
        self.assertTrue(torch.equal(a["weights"], b["weights"]))
        for head in a["log_probs"]:
            self.assertTrue(torch.equal(a["log_probs"][head], b["log_probs"][head]))
        with self.assertRaises(ValueError):
            ExpertPolicy.from_checkpoint(state)

    def test_expert_round_trip(self):
        e = ExpertPolicy(32)
        e2 = ExpertPolicy.from_checkpoint(e.to_payload(strategy="strong"))
        flat, slot = batch()[:2]
        self.assertTrue(torch.equal(e(flat, slot)["store"], e2(flat, slot)["store"]))

    def test_losses(self):
        m, (flat, slot, tokens, mask, masks) = make(), batch()
        out = m(flat, slot, tokens, mask, masks)
        self.assertEqual(losses.aux_losses(out["aux"], {"event_kind": None}), {})
        got = losses.aux_losses(out["aux"], {"style": torch.zeros(B, interface.MAX_RIVALS, dtype=torch.long)})
        self.assertEqual(list(got), ["style"])
        self.assertAlmostEqual(float(losses.load_balance_loss(torch.full((B, K), 1 / K))), 1.0, places=5)
        self.assertEqual(losses.mixture_entropy(out["log_probs"]["store"]).shape, (B,))


if __name__ == "__main__":
    unittest.main()
