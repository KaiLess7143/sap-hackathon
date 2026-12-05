import json
import tempfile
import unittest
from pathlib import Path

import torch

from bot.training.checkpoint import validate_v6
from bot.training.experts import bc, datagen
from bot.training.experts.policy import ExpertPolicy


class GuardTests(unittest.TestCase):
    def test_excluded_seeds_raise(self):
        for bad in (5000, 5049, 10000, 10049):
            with self.assertRaises(ValueError):
                datagen.check_seeds([bad])
            with self.assertRaises(ValueError):
                datagen.play_game("two_store", bad, 0)
        datagen.check_seeds([4999, 5050, 9999, 10050])
        with tempfile.TemporaryDirectory() as out, self.assertRaises(ValueError):
            datagen.generate("two_store", 3, out, workers=1, seed=4998)  # covers 5000

    def test_rival_pool_excludes_held_out_and_teacher(self):
        for teacher in ("two_store", "strong"):
            pool = datagen.rival_pool(teacher)
            self.assertTrue(pool)
            self.assertFalse(set(pool) & datagen.HELD_OUT_STYLES)
            self.assertNotIn(teacher, pool)


class BcPipelineTests(unittest.TestCase):
    def test_datagen_bc_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            res = datagen.generate("two_store", 2, tmp / "data", workers=1, seed=1, ticks=3,
                                   records=tmp / "rec", records_games=1)
            self.assertEqual(len(res), 1)
            self.assertEqual(len(list((tmp / "rec").glob("*.json"))), 1)  # only the first game is recorded
            ck, mj = tmp / "x.pt", tmp / "m.json"
            m = bc.train_bc("two_store", tmp / "data", ck, epochs=1, batch=64, hidden=16, seed=0, metrics=mj)
            policy = ExpertPolicy.from_checkpoint(str(ck))
            state = torch.load(ck)
            validate_v6(state)
            self.assertEqual(state["extra"]["strategy"], "two_store")
            self.assertEqual(state["extra"]["data_seeds"], [1, 2])
            self.assertFalse(torch.equal(policy.flat_std, torch.ones_like(policy.flat_std)))
            keys = json.loads(mj.read_text())
            for k in ("train_loss", "val_loss", "heldout_accuracy", "samples", "teacher_conversion_error_mean"):
                self.assertIn(k, keys)
            self.assertEqual(m["samples"]["train_games"], 1)
            self.assertEqual(m["samples"]["val_games"], 1)
            self.assertTrue(set(keys["heldout_accuracy"]) & {"store", "bid"})


if __name__ == "__main__":
    unittest.main()
