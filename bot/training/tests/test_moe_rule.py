import unittest

import numpy as np

from bot.training import interface
from bot.training.moe_rule.bot import NumpyRouter, RandomRouter, RuleMoEBot
from bot.training.moe_rule.common import EXPERTS, HELD_OUT, K, TRAIN_ROSTER, lobby_specs, train_lobby
from bot.training.tournament.common import Game


def random_weights(d=128, layers=2, seed=0):
    r = np.random.RandomState(seed)
    n = lambda *s: (r.randn(*s) * 0.1).astype(np.float32)  # noqa: E731
    w = {"encoder.proj.weight": n(d, interface.TOKEN_DIM), "encoder.proj.bias": n(d),
         "encoder.norm.weight": 1 + n(d), "encoder.norm.bias": n(d), "encoder.query": n(d),
         "head.weight": n(K, d), "head.bias": n(K)}
    for i in range(layers):
        p = f"encoder.blocks.layers.{i}."
        w.update({p + "self_attn.in_proj_weight": n(3 * d, d), p + "self_attn.in_proj_bias": n(3 * d),
                  p + "self_attn.out_proj.weight": n(d, d), p + "self_attn.out_proj.bias": n(d),
                  p + "linear1.weight": n(4 * d, d), p + "linear1.bias": n(4 * d),
                  p + "linear2.weight": n(d, 4 * d), p + "linear2.bias": n(d),
                  p + "norm1.weight": 1 + n(d), p + "norm1.bias": n(d), p + "norm2.weight": 1 + n(d),
                  p + "norm2.bias": n(d)})
    return w


class FixedRouter:
    def __init__(self, picks):
        self.picks = list(picks)

    def logits(self, tokens, mask):
        out = np.zeros(K)
        out[self.picks.pop(0) if len(self.picks) > 1 else self.picks[0]] = 1
        return out


class Lobbies(unittest.TestCase):
    def test_train_has_no_held_out_and_eval_does(self):
        import random
        for s in range(30):
            kind = train_lobby(random.Random(s))
            specs = lobby_specs(kind, 20000 + s, "raw:champion")
            self.assertEqual(len(specs), 20)
            self.assertFalse({x[4:] for x in specs} & set(HELD_OUT))
        self.assertTrue({x[4:] for x in lobby_specs("heldout", 5000, "raw:champion")} >= set(HELD_OUT))
        self.assertEqual(sum(x == "raw:sniper" for x in lobby_specs("crowd:sniper", 7, "raw:champion")), 9 + 0)

    def test_paired_fields(self):
        a, b = lobby_specs("mixed", 5003, "raw:champion"), lobby_specs("mixed", 5003, "raw:two_store")
        self.assertEqual([x for i, x in enumerate(a) if i != 5003 % 20], [x for i, x in enumerate(b) if i != 5003 % 20])


class Bot(unittest.TestCase):
    def test_segments_and_expert_switch(self):
        seg = 10
        bot = RuleMoEBot(0, FixedRouter([3, 4, 5, 6, 7, 8, 9]), k=seg)
        game = Game(1, lobby_specs("mixed", 1, "raw:champion")[:1] + ["raw:strong"] * 19, playing_ticks=40)
        game.bots[0] = bot
        game.run()
        self.assertEqual([t["phase"] for t in bot.trace], ["AUCTION"] + ["PLAYING"] * 4)
        self.assertEqual([t["tick"] for t in bot.trace[1:]], [0, 10, 20, 30])
        self.assertEqual([t["idx"] for t in bot.trace], [3, 4, 5, 6, 7])

    def test_open_bidding_reaches_experts(self):
        bot = RuleMoEBot(0, RandomRouter())
        bot.configure_open_bidding(True, {4})
        self.assertTrue(all(e.cfg["timing"] == "open" and e.avoid_teams == {4} for e in bot.experts))

    def test_numpy_router_ignores_padding(self):
        r = NumpyRouter(random_weights())
        rs = np.random.RandomState(1)
        tok = rs.randn(interface.TOKEN_COUNT, interface.TOKEN_DIM).astype(np.float32)
        mask = np.zeros(interface.TOKEN_COUNT, bool)
        mask[:20] = True
        tok2 = tok.copy()
        tok2[20:] = 99
        self.assertEqual(r.logits(tok, mask).shape, (K,))
        np.testing.assert_allclose(r.logits(tok, mask), r.logits(tok2, mask), atol=1e-4)

    def test_safe_bot_falls_back_to_champion_on_router_error(self):
        class Bad:
            def logits(self, *a):
                raise RuntimeError("boom")
        bot = RuleMoEBot(0, Bad(), safe=True)
        game = Game(2, ["raw:strong"] * 20, playing_ticks=5)
        game.bots[0] = bot
        game.run()
        self.assertEqual({t["idx"] for t in bot.trace}, {0})
        self.assertIn("boom", bot.fallback_reason)


class TorchEquivalence(unittest.TestCase):
    def test_numpy_matches_torch(self):
        try:
            import torch
        except ImportError:
            self.skipTest("no torch")
        from bot.training.moe_rule import train
        torch.manual_seed(0)
        m = train.build_model().eval()
        # non-trivial weights everywhere (LayerNorm/bias default to 1/0)
        with torch.no_grad():
            for p in m.parameters():
                p.add_(torch.randn_like(p) * 0.05)
        import tempfile, os
        path = os.path.join(tempfile.mkdtemp(), "r.npz")
        train.export_npz(m, path)
        self.assertLess(train.check_equiv(m, path, n=6), 1e-3)


if __name__ == "__main__":
    unittest.main()
