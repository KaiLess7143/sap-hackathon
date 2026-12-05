import json
import tempfile
import unittest
from unittest import mock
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

    def test_early_stopping_and_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            datagen.generate("two_store", 4, tmp / "data", workers=1, seed=1, ticks=3)
            ck, mj = tmp / "x.pt", tmp / "m.json"
            m = bc.train_bc("two_store", tmp / "data", ck, epochs=40, batch=64, hidden=16, seed=0, metrics=mj,
                            patience=1, ordinal_smooth=0.1, dropout=0.1, cosine=True)
            for k in ("best_epoch", "epochs_run", "train_loss_history", "val_loss_history", "heldout_top3_accuracy"):
                self.assertIn(k, json.loads(mj.read_text()))
            self.assertLess(m["epochs_run"], 40)  # patience 1 stops long before 40 epochs
            self.assertEqual(len(m["val_loss_history"]), m["epochs_run"])
            self.assertEqual(m["best_epoch"], 1 + m["val_loss_history"].index(min(m["val_loss_history"])))
            self.assertAlmostEqual(m["val_loss"], min(m["val_loss_history"]), places=3)  # best state was restored
            self.assertTrue(set(m["heldout_top3_accuracy"]) <= set(bc.ORDINAL))
            ExpertPolicy.from_checkpoint(str(ck))  # dropout leaves state_dict keys unchanged

    def test_soft_targets(self):
        mask = torch.ones(3, 33, dtype=torch.bool)
        t = bc.soft_targets(torch.tensor([5, 0, 32]), mask, 32, 0.1)
        self.assertTrue(torch.allclose(t.sum(1), torch.ones(3)))
        self.assertAlmostEqual(t[0, 5].item(), 0.9, places=5)
        self.assertAlmostEqual(t[0, 4].item(), 0.05, places=5)
        self.assertAlmostEqual(t[1, 1].item(), 0.1, places=5)  # edge: all smoothing to the single neighbour
        self.assertEqual(t[2, 32].item(), 1.0)  # shield stays one-hot
        mask[0, 6] = False
        t = bc.soft_targets(torch.tensor([5, 0, 32]), mask, 32, 0.1)
        self.assertAlmostEqual(t[0, 4].item(), 0.1, places=5)

    def test_cli_args(self):
        with mock.patch.object(bc, "train_bc", return_value={k: 0 for k in (
                "best_epoch", "epochs_run", "train_loss", "val_loss", "heldout_accuracy", "heldout_top3_accuracy",
                "teacher_conversion_error_mean")}) as tb:
            bc.main(["--teacher", "t", "--data", "d", "--out", "o"])
            self.assertEqual(tb.call_args.args[3], 30)
            self.assertEqual(tb.call_args.args[10:], (4, 1e-2, 0.0, 0.0, False))
            bc.main(["--teacher", "t", "--data", "d", "--out", "o", "--patience", "2", "--weight-decay", "0.1",
                     "--dropout", "0.2", "--ordinal-smooth", "0.1", "--cosine", "--epochs", "5"])
            self.assertEqual(tb.call_args.args[3], 5)
            self.assertEqual(tb.call_args.args[10:], (2, 0.1, 0.2, 0.1, True))


if __name__ == "__main__":
    unittest.main()
