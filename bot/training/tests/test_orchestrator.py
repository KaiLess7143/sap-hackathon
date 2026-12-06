import json
import os
import tempfile
import unittest

from bot.training.orchestrator import memory as M, selector as S
from bot.training.orchestrator.bot import OrchestratorBot

POOL = ("a", "b", "c")
F1 = {"T": 500, "teams": 20, "stores_per_team": 2.0, "share2": 0.5, "pop": 800.0, "popcv": 0.4, "cash": 100000.0}
F2 = dict(F1, T=100, teams=8)


def rec(plan, score, f=F1, source="sim", i=0):
    return {"id": f"{plan}{i}", "source": source, "features": f, "plan": plan, "score": score, "rank": 1, "teams": 20}


class T(unittest.TestCase):
    def test_deterministic(self):
        rs = [rec("a", .4, i=1), rec("b", .9, i=2), rec("c", .6, i=3), rec("a", .2, F2, i=4), rec("c", .95, F2, i=5)]
        picks = {S.select(F1, rs, POOL) for _ in range(20)} | {S.select(F1, list(reversed(rs)), POOL)}
        self.assertEqual(picks, {"b"})
        self.assertEqual(S.select(F2, rs, POOL), "c")

    def test_tie_priority_and_empty(self):
        self.assertEqual(S.select(F1, [], POOL), "a")
        rs = [rec("a", .5), rec("b", .5), rec("c", .5)]
        self.assertEqual(S.select(F1, rs, POOL), "a")
        self.assertEqual(S.select(F1, rs, ("c", "b", "a")), "c")

    def test_practice_explores_final_does_not(self):
        rs = [rec("a", .6, i=i) for i in range(30)] + [rec("b", .55, i=1)]
        self.assertEqual(S.select(F1, rs, POOL, mode="final"), "a")
        self.assertEqual(S.select(F1, rs, POOL, mode="practice"), "c")  # never tried: largest bonus

    def test_round_trip_and_atomic(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.json")
            M.append(p, rec("a", .7))
            M.append(p, rec("b", .1))
            self.assertEqual([r["plan"] for r in M.load(p)["records"]][-2:], ["a", "b"])
            self.assertFalse([f for f in os.listdir(d) if f.endswith(".tmp")])

    def test_corrupt_falls_back_to_prior(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.json")
            for bad in ("{not json", json.dumps({"records": "x"}), ""):
                open(p, "w").write(bad)
                self.assertEqual(M.load(p)["records"], M.load_prior()["records"])
            M.append(p, rec("a", .7))  # a corrupt file is replaced, not fatal
            self.assertEqual(M.load(p)["records"][-1]["plan"], "a")
            self.assertEqual(M.load("/nonexistent/x.json")["records"], M.load_prior()["records"])

    def test_selector_error_falls_back(self):
        class E:  # no map: features raise
            teams, playing_ticks = {}, 5
        b = OrchestratorBot(0, records=[], pool=("winner", "champion"), fallback="champion")
        self.assertEqual(b._pick(E()), "champion")
        self.assertIn("selector", b.fallback_reason)


if __name__ == "__main__":
    unittest.main()
