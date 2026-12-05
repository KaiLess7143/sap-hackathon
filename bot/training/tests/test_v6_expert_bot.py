import os
import tempfile
import unittest

import torch

from bot.training import interface
from bot.training.experts.bot import V6ExpertBot
from bot.training.experts.policy import ExpertPolicy
from bot.training.tournament.common import Game, make_expert


def tiny_checkpoint(path, normalise=True):
    torch.manual_seed(0)
    p = ExpertPolicy(16)
    if normalise:
        flat = torch.rand(50, interface.FLAT_DIM) * 1000
        flat[:, 3] = 7.0  # constant feature
        p.set_normalisation(*ExpertPolicy.compute_normalisation(flat))
    torch.save(p.to_payload(strategy="tiny"), path)
    return p


class NormalisationTests(unittest.TestCase):
    def test_saved_checkpoint_reproduces_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.pt")
            p = tiny_checkpoint(path).eval()
            q = ExpertPolicy.from_checkpoint(path).eval()
        flat, slot = torch.rand(5, interface.FLAT_DIM) * 1000, torch.zeros(5, 2)
        self.assertTrue(torch.equal(p.flat_std, q.flat_std))
        self.assertEqual(float(q.flat_std[3]), 1.0)
        a, b = p(flat, slot), q(flat, slot)
        self.assertTrue(all(torch.allclose(a[k], b[k]) for k in a))
        # raw input == manually normalised input through an identity-normalised copy
        ident = ExpertPolicy(16).eval()
        ident.load_state_dict(q.state_dict())
        ident.set_normalisation(torch.zeros_like(q.flat_mean), torch.ones_like(q.flat_std))  # the load copied the stats too
        c = ident((flat - q.flat_mean) / q.flat_std, slot)
        self.assertTrue(all(torch.allclose(a[k], c[k], atol=1e-5) for k in a))


class V6ExpertBotTests(unittest.TestCase):
    SPECS = ["rule:strong", "rule:adaptive", "rule:multi_supplier"] * 6

    def play(self, path, greedy=True):
        """Plays a game with two expert seats; asserts every expert action was accepted by the engine."""
        g = Game(5, [f"expert:{path}"] * 2 + self.SPECS, playing_ticks=40)
        for b in g.bots[:2]:
            b.greedy = greedy
        e, errors = g.engine, []
        orig = e.submit_bid

        def bid(t, r, a):
            ok = orig(t, r, a)
            if t < 2 and not ok:
                errors.append(e.last_bid_error)
            return ok

        e.submit_bid = bid
        e = g.run()
        # cooldown, already-leading and too-low (a rival bid first) are ordinary races, anything else means an illegal bid
        self.assertEqual(set(errors) - {"BID_RATE_LIMITED", "ALREADY_LEADING", "ROUND_EXPIRED", "BID_TOO_LOW"}, set())
        return [e.net_worth(t) for t in sorted(e.teams)]

    def test_full_game_deterministic_and_legal(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.pt")
            tiny_checkpoint(path)
            self.assertIsInstance(make_expert(f"expert:{path}", 0), V6ExpertBot)
            self.assertEqual(self.play(path), self.play(path))

    def test_sampled_deterministic_given_seed(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.pt")
            tiny_checkpoint(path, normalise=False)
            self.assertEqual(self.play(path, greedy=False), self.play(path, greedy=False))


if __name__ == "__main__":
    unittest.main()
