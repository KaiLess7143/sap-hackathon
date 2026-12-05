import random
import unittest

from bot.training.live_v6 import LiveV6Bot
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules


def sim():
    return Engine(load_map(), list(range(4)), starting_balance=100000, playing_ticks=6,
                  rng=random.Random(1), rules=GameRules(auction_round_duration_ms=10000))


def bot(style="champion", **kw):
    b = LiveV6Bot(0, STYLES[style](0), STYLES["champion"](0), log=lambda m: None)
    b.set_open_bidding(True, **kw)
    return b


class NoSnipeTests(unittest.TestCase):
    def test_bids_at_round_start_below_cap_and_reraises(self):
        for style in ("champion", "two_store"):
            e, b = sim(), bot(style)
            r = e.open_rounds[0]
            e.now_ms = r.ends_at_ms - 9500  # round just opened: the snipe would wait
            self.assertTrue(b.auction_due(e))
            sid, amount = b.decide_auction(e)
            cap = b.primary._cap(e, e.round_for_store(sid), set(), set())[0]
            self.assertIsNotNone(amount)
            self.assertLessEqual(amount, cap)
            e.submit_bid(0, e.round_for_store(sid).id, amount)
            e.now_ms += 600
            self.assertFalse(b.auction_due(e))  # we lead
            e.submit_bid(1, e.round_for_store(sid).id, amount + 10)
            e.now_ms += 600
            self.assertTrue(b.auction_due(e))  # outbid -> answer
            _, again = b.decide_auction(e)
            self.assertTrue(again is None or amount + 10 < again <= cap)

    def test_never_above_cap(self):
        e, b = sim(), bot()
        r = e.open_rounds[0]
        cap = b.primary._cap(e, r, set(), set())[0]
        e.submit_bid(1, r.id, cap + 5)
        e.now_ms = r.ends_at_ms - 5000
        sid, amount = b.decide_auction(e)
        if sid == r.store_id:
            self.assertIsNone(amount)

    def test_avoid_teams_not_outbid(self):
        e, b = sim(), bot(avoid_teams={1})
        for r in e.open_rounds:
            e.submit_bid(1, r.id, 5)
            e.now_ms = r.ends_at_ms - 5000
        self.assertIsNone(b.decide_auction(e)[1])


if __name__ == "__main__":
    unittest.main()
