import unittest

from bot.training import interface
from bot.training.experts import diagnose as d


def game(variant, nw_bc, nw_teacher=1000.0, error=None, qualified=True):
    if error:
        return {"variant": variant, "seed": 1, "error": error}
    return {"variant": variant, "seed": 1, "seats": [
        {"role": "focus", "spec": "rule:x", "bc": False, "net_worth": nw_teacher, "qualified": True, "stores": 2},
        {"role": "focus", "spec": "expert:p", "bc": True, "net_worth": nw_bc, "qualified": qualified, "stores": 1},
        {"role": "background", "spec": "expert:p", "bc": True, "net_worth": 5.0, "qualified": False, "stores": 0}]}


class GroupTests(unittest.TestCase):
    def test_groups_cover_every_head_once(self):
        heads = [h for g in d.GROUPS.values() for h in g]
        self.assertCountEqual(heads, list(interface.HEADS))

    def test_variants(self):
        self.assertEqual(set(d.VARIANTS["all_teacher"][1]), set(interface.HEADS))
        self.assertEqual(d.VARIANTS["none"][1], ())
        self.assertTrue(d.VARIANTS["fastpoll"][2])
        self.assertIsNone(d.VARIANTS["teacher"][1])


class CombineTests(unittest.TestCase):
    T = {"price": 3, "contract": 1, "supplier": 2, "markup": 1, "quantity": 9, "duration": 4}
    E = {"price": 7, "contract": 0, "supplier": 0, "markup": 0, "quantity": 0, "duration": 0}

    def test_group_taken_from_teacher(self):
        out = d.combine_playing(self.T, self.E, d.GROUPS["price_markup"])
        self.assertEqual((out["price"], out["markup"], out["contract"], out["quantity"]), (3, 1, 0, 0))

    def test_placeholder_params_not_used(self):
        t = {**self.T, "contract": 0, "markup": 0}
        e = {**self.E, "markup": 4}
        self.assertEqual(d.combine_playing(t, e, ("price", "markup"))["markup"], 4)
        self.assertEqual(d.combine_playing(t, e, ("price", "markup"))["price"], 3)

    def test_no_teacher_action_and_all_heads(self):
        self.assertEqual(d.combine_playing(None, self.E, interface.HEADS), self.E)
        self.assertEqual(d.combine_playing(self.T, self.E, interface.HEADS), self.T)
        self.assertEqual(d.combine_playing(self.T, self.E, ()), self.E)


class StatsTests(unittest.TestCase):
    def test_playing_agreement_skips_params_without_sign(self):
        s = {}
        d.record_playing(s, {**CombineTests.T, "contract": 0}, {**CombineTests.E, "price": 4})
        d.record_playing(s, CombineTests.T, {**CombineTests.E, "price": 3, "quantity": 8})
        t = d.agreement_table(s)
        self.assertEqual(t["price"], {"n": 2, "acc": 0.5, "within1": 1.0})
        self.assertEqual(t["quantity"]["n"], 1)
        self.assertEqual((t["quantity"]["acc"], t["quantity"]["within1"]), (0.0, 1.0))
        self.assertNotIn("store", t)
        self.assertEqual(s["contract_confusion"], {"teacher0_expert0": 1, "teacher1_expert0": 1})

    def test_auction_counts(self):
        s = {}
        d.record_auction(s, {"store": 3, "bid": 0}, 1, 0, 2)  # teacher passes, expert would bid
        d.record_auction(s, {"store": 3, "bid": 4}, 3, 4, 4)
        self.assertEqual(s["auction"], {"polls": 2, "teacher_bids": 1, "expert_bids": 2, "both_bid": 1})
        self.assertEqual(s["heads"]["store"], {"n": 1, "hit": 1, "near1": 0})
        self.assertEqual(s["heads"]["bid"]["n"], 2)

    def test_merge(self):
        self.assertEqual(d.merge_stats({"a": {"x": 1}, "b": 2}, {"a": {"x": 2, "y": 1}, "c": 3}),
                         {"a": {"x": 3, "y": 1}, "b": 2, "c": 3})


class SummaryTests(unittest.TestCase):
    def test_table_and_ratio(self):
        results = [game("bc_only", 100.0, 1000.0), game("bc_only", 300.0, 1000.0), game("teacher_all", 900.0),
                   game("teacher_store_bid", 0, error="Traceback\nValueError: boom")]
        self.assertEqual(d.teacher_reference(results), 1000.0)
        rows = {r["variant"]: r for r in d.summarize(results)}
        self.assertEqual(rows["bc_only"]["mean_net_worth"], 200.0)  # background copy excluded
        self.assertAlmostEqual(rows["bc_only"]["ratio_vs_teacher"], 0.2)
        self.assertEqual((rows["bc_only"]["qualified"], rows["bc_only"]["seats"]), (2, 2))
        self.assertEqual(rows["teacher_all"]["ratio_vs_teacher"], 0.9)
        self.assertEqual((rows["teacher_store_bid"]["failed"], rows["teacher_store_bid"]["errors"]),
                         (1, ["ValueError: boom"]))
        self.assertIsNone(rows["teacher_store_bid"]["mean_net_worth"])
        text = d.format_table(list(rows.values()), 1000.0)
        for name in rows:
            self.assertIn(name, text)


class BcLabelTests(unittest.TestCase):
    def test_placeholder_contract_labels_ignored(self):
        try:
            import torch
        except ImportError:
            self.skipTest("torch missing")
        from bot.training.experts.bc import ignore_unused_contract_labels
        a = {h: torch.tensor([0, 2, 5]) for h in interface.HEADS}
        a["contract"] = torch.tensor([0, interface.CONTRACT_SIGN, -1])
        out = ignore_unused_contract_labels(a)
        self.assertEqual(out["quantity"].tolist(), [-1, 2, -1])
        self.assertEqual(out["supplier"].tolist(), [-1, 2, -1])
        self.assertEqual(out["price"].tolist(), [0, 2, 5])


if __name__ == "__main__":
    unittest.main()
