import copy
import json
import os
import tempfile
import unittest

import torch

from bot.training.checkpoint import validate_v6
from bot.training.experts import ppo_kl
from bot.training.experts.policy import ExpertPolicy

ROSTER = ["rule:strong", "rule:sloppy"]
ENV = {"playing_ticks": 3}


def tiny_bc(path):
    torch.manual_seed(0)
    torch.save(ExpertPolicy(16).to_payload(strategy="tiny"), path)


def run(d, **kw):
    args = dict(strategy="tiny", bc=os.path.join(d, "bc.pt"), out=os.path.join(d, "out"), updates=2, samples=64,
                epochs=1, minibatch=32, workers=1, value_warmup=1, roster=ROSTER, env_kwargs=ENV, log=lambda s: None)
    args.update(kw)
    return ppo_kl.train(**args)


class AdvantageTests(unittest.TestCase):
    def test_normalised_per_phase(self):
        adv = torch.tensor([1.0, 3.0, 5.0, 100.0, 300.0, 500.0, 7.0])
        phase = torch.tensor([0, 0, 0, 1, 1, 1, 1])
        out = ppo_kl.normalize_advantages(adv, phase)
        for p in (0, 1):
            self.assertAlmostEqual(float(out[phase == p].mean()), 0.0, places=5)
            self.assertAlmostEqual(float(out[phase == p].std(unbiased=False)), 1.0, places=4)

    def test_single_sample_phase_and_missing_phase(self):
        out = ppo_kl.normalize_advantages(torch.tensor([2.0, 4.0, 9.0]), torch.tensor([0, 0, 1]))
        self.assertEqual(float(out[2]), 0.0)
        out = ppo_kl.normalize_advantages(torch.tensor([2.0, 4.0]), torch.tensor([1, 1]))
        self.assertTrue(torch.isfinite(out).all())


class RosterTests(unittest.TestCase):
    def test_default_roster(self):
        r = ppo_kl.default_roster("sniper", ["/no/such/v5.pt"])
        self.assertNotIn("rule:sniper", r)
        for h in ppo_kl.HELD_OUT:
            self.assertNotIn(f"rule:{h}", r)
        self.assertTrue(all(x.startswith("rule:") for x in r))  # missing v5 path skipped silently
        self.assertIn("rule:strong", r)


class PpoKlTests(unittest.TestCase):
    def test_kl_zero_when_policy_equals_bc(self):
        with tempfile.TemporaryDirectory() as d:
            tiny_bc(os.path.join(d, "bc.pt"))
            policy = ExpertPolicy.from_checkpoint(os.path.join(d, "bc.pt")).eval()
            job = dict(state={k: v.numpy() for k, v in policy.state_dict().items()}, hidden=16, roster=ROSTER,
                       env_kwargs=ENV, quota=20, gamma=0.999, lam=0.95, seed0=20000)
            data, eps = ppo_kl._to_batch([ppo_kl.rollout_job(job)])
            self.assertGreater(len(eps), 0)
            self.assertTrue(((data["act"] >= 0)).all())
            bc = copy.deepcopy(policy)
            t = ppo_kl.head_terms(policy, bc, data)
            self.assertLess(float(t["kl"].abs().max()), 1e-9)
            self.assertTrue(torch.isfinite(t["entropy"]).all())
            # behaviour log-prob recorded by the worker matches the learner's recomputation
            self.assertTrue(torch.allclose(t["logp"], data["logp"], atol=1e-3))
            with torch.no_grad():
                policy.heads["price"].bias += torch.randn_like(policy.heads["price"].bias)
            self.assertGreater(float(ppo_kl.head_terms(policy, bc, data)["kl"].sum()), 0.0)

    def test_two_updates_checkpoint_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            tiny_bc(os.path.join(d, "bc.pt"))
            m = run(d, metrics=os.path.join(d, "m.json"))
            out = os.path.join(d, "out")
            self.assertEqual(m["updates_done"], 2)
            for name in ("ppo_last.pt", "ppo_best.pt", "state.json"):
                self.assertTrue(os.path.exists(os.path.join(out, name)), name)
            state = torch.load(os.path.join(out, "ppo_last.pt"), map_location="cpu")
            validate_v6(state)
            self.assertEqual(state["update"], 2)
            ExpertPolicy.from_checkpoint(os.path.join(out, "ppo_last.pt"))
            ExpertPolicy.from_checkpoint(os.path.join(out, "ppo_best.pt"))
            st = json.load(open(os.path.join(out, "state.json")))
            self.assertTrue(st["done"])
            self.assertEqual(st["update"], 2)
            self.assertEqual(json.load(open(os.path.join(d, "m.json")))["updates_done"], 2)
            # resume continues the counter
            m = run(d, updates=3, resume=True, kl_limit=1e9, drop_limit=1e9)
            self.assertEqual(m["updates_done"], 3, m.get("reason"))
            state = torch.load(os.path.join(out, "ppo_last.pt"), map_location="cpu")
            self.assertEqual(state["update"], 3)
            self.assertEqual([h["update"] for h in state["extra"]["history"]], [1, 2, 3])

    def test_max_minutes_stops_cleanly_and_resumes(self):
        with tempfile.TemporaryDirectory() as d:
            tiny_bc(os.path.join(d, "bc.pt"))
            m = run(d, updates=3, max_minutes=1e-9, kl_limit=1e9, drop_limit=1e9)
            self.assertEqual(m["updates_done"], 1)
            st = json.load(open(os.path.join(d, "out", "state.json")))
            self.assertEqual((st["done"], st["update"]), (False, 1))
            m = run(d, updates=3, resume=True, kl_limit=1e9, drop_limit=1e9)
            self.assertEqual(m["updates_done"], 3, m.get("reason"))

    def test_collapse_guard_keeps_best(self):
        with tempfile.TemporaryDirectory() as d:
            tiny_bc(os.path.join(d, "bc.pt"))
            m = run(d, updates=3, value_warmup=0, kl_limit=-1.0)
            self.assertEqual(m["reason"], "collapse")
            out = os.path.join(d, "out")
            self.assertTrue(os.path.exists(os.path.join(out, "ppo_best.pt")))
            self.assertFalse(os.path.exists(os.path.join(out, "ppo_last.pt")))
            self.assertTrue(json.load(open(os.path.join(out, "state.json")))["done"])


if __name__ == "__main__":
    unittest.main()
