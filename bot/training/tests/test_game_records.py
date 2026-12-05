import json
import tempfile
import unittest
from pathlib import Path

from bot.training import game_records
from bot.training.tournament import run
from bot.training.tournament.common import Game
from runs.journal import render

PARTS = ["rule:strong", "rule:adaptive", "rule:multi_supplier"]
TICKS = 12


class GameRecordTests(unittest.TestCase):
    def test_off_by_default_and_records_do_not_change_play(self):
        self.assertIsNone(game_records.make(None, "x", [], 0))
        plain = Game(2, ["rule:strong"] * 10 + ["rule:adaptive"] * 10, playing_ticks=TICKS).run()
        with tempfile.TemporaryDirectory() as d:
            g = Game(2, ["rule:strong"] * 10 + ["rule:adaptive"] * 10, playing_ticks=TICKS)
            g.recorder = game_records.make(d, "2-mixed", g.specs, 2, "mixed")
            rec = g.run()
            self.assertEqual([plain.net_worth(t) for t in plain.teams], [rec.net_worth(t) for t in rec.teams])
            doc = json.loads((Path(d) / "2-mixed.json").read_text())
        self.assertEqual(len(doc["net_worth"]), 20)
        self.assertEqual(len(doc["net_worth"][0]), TICKS)
        self.assertEqual([row[-1] for row in doc["net_worth"]], [rec.net_worth(t) for t in sorted(rec.teams)])
        self.assertEqual(len(doc["price"]), len(doc["map"]["stores"]))
        self.assertEqual(len(doc["price"][0]), TICKS)
        self.assertEqual(sorted(r["rank"] for r in doc["final"])[0], 1)
        self.assertTrue(doc["auction"] and all(r["store"] in range(len(doc["owner"])) for r in doc["auction"]))
        for r in doc["auction"]:
            if r["winner"] >= 0:
                self.assertEqual(doc["owner"][r["store"]], r["winner"])
                self.assertEqual(sum(b[3] for b in r["bids"]), 1)

    def test_runner_flag_and_render(self):
        with tempfile.TemporaryDirectory() as d:
            games, out = Path(d) / "games", Path(d) / "out"
            run.main(["--participants", ",".join(PARTS), "--lobby", "mixed", "--seeds", "0:3",
                      "--ticks", str(TICKS), "--workers", "1", "--out", str(Path(d) / "res"),
                      "--records", str(games)])
            self.assertEqual(sorted(p.name for p in games.glob("*.json")),
                             ["0-mixed.json", "1-mixed.json", "2-mixed.json"])
            self.assertLess(max(p.stat().st_size for p in games.glob("*.json")), 1_000_000)
            render.main(["--games", str(games), "--out", str(out / "batch-001"), "--batch", "1",
                         "--prev", str(games)])
            for name in ("boxplot.png", "networth.png", "map.png", "section.md"):
                self.assertGreater((out / "batch-001" / name).stat().st_size, 0, name)
            md = (out / "batch-001" / "section.md").read_text()
        self.assertIn("## Batch 1 (games 1-3)", md)
        self.assertIn("rule:strong", md)
        self.assertIn("### Analysis", md)


if __name__ == "__main__":
    unittest.main()
