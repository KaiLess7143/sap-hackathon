"""Focused tests for the paired candidate evaluator."""
from __future__ import annotations

import unittest

from bot.training.evaluate import (
    LOBBIES,
    load_config,
    lobby_layout,
    markdown_report,
    resolve_seeds,
    summarize,
)
from bot.training.tournament.common import BACKGROUND_STYLES


class SeedSetTests(unittest.TestCase):
    def test_selection_and_held_out_ranges(self):
        config = load_config()
        self.assertEqual(resolve_seeds(config, "selection", False), list(range(5000, 5050)))
        self.assertEqual(resolve_seeds(config, "held_out", True), list(range(10000, 10050)))

    def test_held_out_requires_final_flag(self):
        with self.assertRaisesRegex(ValueError, "--final"):
            resolve_seeds(load_config(), "held_out", False)


class LobbyTests(unittest.TestCase):
    def test_all_lobbies_have_twenty_seats_and_focus_pair(self):
        participants = ["rule:champion", "rule:multi_supplier"]
        config = load_config()
        for lobby in LOBBIES:
            with self.subTest(lobby=lobby):
                seats = lobby_layout(participants, lobby, 5000, "selection",
                                     config["held_out_styles"], participants[1], participants[0])
                self.assertEqual(len(seats), 20)
                self.assertEqual(sum(role == "focus" for _, role in seats), 2)
                self.assertEqual({spec for spec, role in seats if role == "focus"}, set(participants))

    def test_selection_background_excludes_held_out_styles(self):
        config = load_config()
        seats = lobby_layout(["rule:champion", "rule:multi_supplier"], "rule_heavy", 3,
                             "selection", config["held_out_styles"], "rule:champion", "rule:multi_supplier")
        held = {f"rule:{style}" for style in config["held_out_styles"]}
        self.assertFalse(any(spec in held for spec, role in seats if role == "background"))
        self.assertGreater(len(BACKGROUND_STYLES), 0)


class ReportTests(unittest.TestCase):
    def test_summarize_pairs_net_worth_against_reference(self):
        rows = []
        for lobby in LOBBIES:
            for seed in (1, 2):
                for comparison in ("rule:a", "rule:b"):
                    for spec, worth in (("rule:a", 100 + seed), ("rule:b", 90 + seed)):
                        rows.append({"lobby": lobby, "seed": seed, "candidate": spec,
                                     "comparison_candidate": comparison, "role": "focus",
                                     "net_worth": worth, "qualified": True, "rank": 1,
                                     "stores": 1, "final_cash": worth, "inventory_value": 0,
                                     "contract_refund": 0, "auction_spend": 0, "total_revenue": 0})
        summary = summarize(rows, ["rule:a", "rule:b"], "rule:a")
        self.assertEqual(len(summary), len(LOBBIES) * 2)
        b = next(r for r in summary if r["lobby"] == "mixed" and r["candidate"] == "rule:b")
        self.assertEqual(b["games"], 2)
        self.assertEqual(b["paired_diff_vs_reference"], -10.0)
        self.assertEqual(b["qualification_rate"], 1.0)

    def test_markdown_names_protocol_and_lobbies(self):
        report = markdown_report([], ["rule:champion"], "rule:champion", "selection",
                                 [5000], 1.25)
        self.assertIn("20 teams; 50 ticks; 10 s auction rounds", report)
        for lobby in LOBBIES:
            self.assertIn(f"## {lobby}", report)


if __name__ == "__main__":
    unittest.main()
