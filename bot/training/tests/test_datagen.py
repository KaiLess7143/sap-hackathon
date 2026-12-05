import gzip
import json
import tempfile
import unittest
from array import array
from pathlib import Path

from bot.training.experts import datagen
from bot.training.interface import CONTRACT_NONE, CONTRACT_SIGN, FLAT_DIM

HEADS_BY_PHASE = {0: ("store", "bid"), 1: ("price", "contract", "markup", "quantity", "duration")}


class DatagenTests(unittest.TestCase):
    def test_two_games_counts_and_masks(self):
        calls = {"n": 0}
        orig = datagen.InterfaceBot.decide_auction, datagen.InterfaceBot.act_playing

        def count_auction(self, engine):
            calls["n"] += 1
            return orig[0](self, engine)

        def count_playing(self, engine):
            calls["n"] += len(engine.teams[self.team_id].owned_stores)
            return orig[1](self, engine)

        datagen.InterfaceBot.decide_auction, datagen.InterfaceBot.act_playing = count_auction, count_playing
        try:
            rows = datagen.play_game("multi_supplier", 7, 0) + datagen.play_game("multi_supplier", 8, 1)
        finally:
            datagen.InterfaceBot.decide_auction, datagen.InterfaceBot.act_playing = orig
        self.assertEqual(len(rows), calls["n"])
        self.assertGreater(len(rows), 100)
        for r in rows:
            self.assertEqual(len(r["flat"]), 4 * FLAT_DIM)
            for h in HEADS_BY_PHASE[r["phase"]]:
                if h == "store" and r["action"]["bid"] == 0:
                    continue  # a pass has no target store
                self.assertTrue(r["masks"][h][r["action"][h]], (h, r["action"]))
            if r["phase"] == 1 and r["action"]["contract"] == CONTRACT_SIGN:
                self.assertTrue(r["masks"]["supplier"][r["action"]["supplier"]])
            if r["phase"] == 1:
                self.assertEqual(sum(r["slot"]), 1.0)
        d = datagen.pack(rows, "multi_supplier")
        self.assertEqual(len(d["flat"]), 4 * FLAT_DIM * len(rows))
        self.assertEqual({r["game"] for r in rows}, {0, 1})
        passes = [i for i, r in enumerate(rows) if r["phase"] == 0 and r["action"]["bid"] == 0]
        self.assertTrue(all(d["actions"]["store"][i] == -1 for i in passes))

    def test_generate_writes_shards(self):
        with tempfile.TemporaryDirectory() as out:
            res = datagen.generate("strong", 2, out, workers=2, seed=3)
            self.assertEqual(sum(r[2] for r in res), 2)
            self.assertEqual(len(list(Path(out).glob("shard_*"))), 2)
            self.assertEqual(sum(r[1] for r in res), len(datagen.play_game("strong", 3, 0)) + len(datagen.play_game("strong", 4, 1)))


if __name__ == "__main__":
    unittest.main()
