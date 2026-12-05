import gzip
import json
import tempfile
import unittest
from pathlib import Path

from bot.training.tournament import playouts, run
from bot.training.tournament.common import (Game, UnknownExpert, breakdown, filter_specs, make_expert)

PARTS = ["rule:strong", "rule:adaptive", "rule:multi_supplier"]


class PlayoutTests(unittest.TestCase):
    def test_copy_replays_identically(self):
        g = Game(3, ["rule:strong"] * 10 + ["rule:adaptive"] * 10, playing_ticks=60)
        for _ in range(100):
            g.step()
        c = g.copy()
        a, b = g.run(), c.run()
        self.assertEqual([a.net_worth(t) for t in a.teams], [b.net_worth(t) for t in b.teams])

    def test_same_bot_same_networth_from_any_state(self):
        g = Game(1, ["rule:strong"] * 20, playing_ticks=60)
        for n in range(g.engine.playing_ticks + 300):
            if g.done:
                break
            if n % 70 == 0:
                w, _ = playouts.label_state(g, 5, ["rule:strong", "rule:strong", "rule:strong"], 0)
                self.assertEqual(len(set(w)), 1, (n, w))
            g.step()

    def test_different_experts_differ(self):
        g = Game(1, ["rule:strong"] * 20, playing_ticks=60)
        w, _ = playouts.label_state(g, 5, ["rule:strong", "rule:multi_supplier"], 0)
        self.assertNotEqual(w[0], w[1])

    def test_phase_coverage(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(3):
                playouts.play_game((PARTS[:2], i, d, 200, 5, 20))
            states = [json.loads(line) for p in sorted(Path(d).glob("*.gz")) for line in gzip.open(p, "rt")]
        auction = sum(s["phase"] == "AUCTION" for s in states) / len(states)
        playing = sum(s["phase"] == "PLAYING" for s in states) / len(states)
        self.assertGreaterEqual(auction, 0.2)
        self.assertGreaterEqual(playing, 0.5)
        self.assertEqual(len(states[0]["net_worths"]), 2)
        self.assertEqual(len(states[0]["tokens"]), len(states[0]["token_mask"]))


class TournamentTests(unittest.TestCase):
    def test_rotation_covers_every_group(self):
        for lobby in run.LOBBIES:
            seen = {p: set() for p in PARTS}
            for seed in range(run.GROUPS):
                seats = run.layout(PARTS, lobby, seed)
                self.assertEqual(len(seats), 20)
                for seat, (spec, role) in enumerate(seats):
                    if role == "focus":
                        seen[spec].add(seat // 4)
            self.assertTrue(all(g == set(range(run.GROUPS)) for g in seen.values()), (lobby, seen))

    def test_reconciliation_and_summary(self):
        rows = [r for lobby in run.LOBBIES for seed in range(2)
                for r in run.play_one((PARTS, lobby, seed, 60))]  # breakdown() asserts the identity
        for r in rows:
            self.assertEqual(r["cash"] + r["inventory_value"] + r["contract_refund"], r["net_worth"])
        summary = run.summarize(rows, PARTS, PARTS[0])
        self.assertEqual(len(summary), 9)
        self.assertEqual(summary[0]["diff_vs_ref"], 0)

    def test_unknown_specs(self):
        with self.assertWarns(UserWarning):
            self.assertEqual(filter_specs(["rule:strong", "rule:no_such_bot"]), ["rule:strong"])
        with self.assertRaises(FileNotFoundError):  # expert: loads a real checkpoint
            make_expert("expert:x.pt", 0)
        with self.assertRaises(UnknownExpert):
            make_expert("bogus", 0)


if __name__ == "__main__":
    unittest.main()
