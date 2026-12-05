import json
import os
import tempfile
import unittest

import numpy as np
import torch

from bot.training.moe import league, train


class GuardTests(unittest.TestCase):
    def test_held_out_style_refused(self):
        held = league.load_held_out()
        self.assertIn("fast_adaptive", held)
        with self.assertRaises(league.HeldOutError):
            league.LeagueSampler(["rule:strong", "rule:fast_adaptive"], [], [], [], held_out=held)
        league.LeagueSampler(["rule:strong"], [], [], [], held_out=held)

    def test_final_needs_files_and_real_run(self):
        with self.assertRaises(league.HeldOutError):
            league.load_held_out("/nonexistent/held_out.yaml", final=True)
        with self.assertRaises(league.HeldOutError):
            train.check_final({"name": "smoke"})

    def test_seeds_skip_eval_ranges(self):
        ranges = train.eval_seed_ranges()
        self.assertIn((5000, 5050), ranges)
        self.assertEqual(train.draw_seed(4999, 0, ranges), 4999)
        self.assertEqual(train.draw_seed(4999, 1, ranges), 5050)

    def test_sampler_mix_and_snapshots(self):
        s = league.LeagueSampler(["rule:strong"], ["expert:/x/a.pt"], ["v5:/x/old.pt"], ["moe:/x/m.pt"], seed=1)
        self.assertAlmostEqual(sum(s.category_weights().values()), 1.0)
        specs = s.sample(2000)
        frac = {k: sum(x.startswith(k) for x in specs) / 2000 for k in ("moe", "expert", "rule", "v5")}
        for k, want in (("moe", .4), ("expert", .3), ("rule", .2), ("v5", .1)):
            self.assertAlmostEqual(frac[k], want, delta=0.05)
        for i in range(10):
            s.add_snapshot(f"moe:/x/snap{i}.pt")
        self.assertEqual(len(s.snapshots), 8)

    def test_collapse_alarm(self):
        a = train.CollapseAlarm()
        both = {"auction": [0.95, 0.05], "playing": [0.92, 0.08]}
        fired = [a.update(both) for _ in range(10)]
        self.assertEqual(fired, [False] * 9 + [True])
        a.update(both)
        self.assertFalse(a.update({"auction": [0.95, 0.05], "playing": [0.5, 0.5]}))
        self.assertEqual(a.run, 0)

    def test_gae(self):
        adv, ret = train.gae(np.array([1.0, 0.0, 2.0]), np.zeros(3), 1.0, 1.0)
        self.assertEqual(adv.tolist(), [3.0, 2.0, 2.0])
        self.assertEqual(ret.tolist(), adv.tolist())


class TrainingTests(unittest.TestCase):
    def test_smoke_run_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = train.make_smoke(d, workers=0)
            logs = []
            state = train.run(cfg, log=logs.append)
            out = cfg["out"]
            self.assertEqual((state["phase"], state["update"]), ("done", 4))
            self.assertTrue(any("supervised router" in m for m in logs))
            self.assertGreaterEqual(state["supervised"]["holdout_acc"], 0.0)
            for f in ("last.pt", "best.pt", "ckpt-1.pt", "ckpt-4.pt", "snapshots/moe-1.pt"):
                self.assertTrue(os.path.exists(os.path.join(out, f)), f)
            rows = [json.loads(line) for line in open(os.path.join(out, "metrics.jsonl"))]
            self.assertEqual([r["phase"] for r in rows], ["router"] * 2 + ["full"] * 2)
            self.assertTrue(all(np.isfinite(r["loss"]) for r in rows))
            self.assertGreater(rows[-1]["kl"], 0.0)  # experts moved away from their start in the full phase
            self.assertEqual(set(rows[0]["router_weights"]), {"auction", "playing"})
            # resume: more full-phase updates continue from last.pt, and a snapshot became a league rival
            cfg["full_updates"] = 3
            logs.clear()
            state = train.run(cfg, log=logs.append)
            self.assertEqual(state["update"], 5)
            self.assertTrue(any("resumed" in m for m in logs))
            self.assertTrue(state["snapshots"])
            moe = torch.load(os.path.join(out, "last.pt"), map_location="cpu")
            self.assertEqual(moe["kind"], "moe")

    def test_rollout_with_workers(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = train.make_smoke(d, workers=2)
            cfg["router_updates"], cfg["full_updates"], cfg["supervised"]["shards"] = 1, 0, None
            self.assertEqual(train.run(cfg, log=lambda m: None)["update"], 1)


if __name__ == "__main__":
    unittest.main()
