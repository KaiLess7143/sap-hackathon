"""The bots built from the practice-server logs play a full game and end with a store and supply."""
import json
import random
import unittest
from pathlib import Path
from types import SimpleNamespace

from bot.training.simulator.engine import Engine
from bot.training.simulator.live_styles import LIVE_STYLES
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.tune_es import _play

MAP = Path(__file__).parents[3] / "openspec/changes/catalog-strategies/real-field/map.json"


class LiveStylesTest(unittest.TestCase):
    def test_games_on_practice_and_random_maps(self):
        names = list(LIVE_STYLES)
        for game_map, ticks in ((load_runtime_map(json.loads(MAP.read_text())), 200),
                                (random_map(random.Random(3), 20), 50)):
            engine = Engine(game_map, list(range(20)), starting_balance=100_000, playing_ticks=ticks,
                            rng=random.Random(1))
            bots = [STYLES[(names + ["strong"] * 16)[i]](i) for i in range(20)]
            _play(engine, bots)
            for i, name in enumerate(names):
                team = engine.teams[i]
                self.assertTrue(team.owned_stores, name)
                self.assertTrue(team.contracts, name)
                self.assertGreaterEqual(team.balance, 0)
                self.assertGreater(team.total_revenue, 0, name)

    def test_winner_leaves_a_weak_first_store(self):
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        stores = sorted((s.id for s in engine.map.stores if s.zone_ids), key=lambda s: bot._worth(engine, s))
        auction = type("Round", (), {"store_id": stores[0]})  # the weakest store, most still to come
        self.assertEqual(bot._cap(engine, auction, set(), set(stores[1:])), (0, False))

    def test_winner_bids_for_a_second_store_on_the_last_round(self):
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        first, last = [s.id for s in engine.map.stores if s.zone_ids][:2]
        engine.store_owner[first] = 0
        for team in engine.teams.values():
            team.owned_stores = {first} if team.id == 0 else {99}  # everyone has a store
        auction = type("Round", (), {"store_id": last})
        self.assertGreater(bot._cap(engine, auction, {first}, set())[0], 10_000)

    def _live_round(self, high=None):
        """A live winner and the best store of the map on sale; set engine.now_ms to ends_at_ms - left."""
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        bot.configure_open_bidding(True, {3})
        best = max((s.id for s in engine.map.stores if s.zone_ids), key=lambda s: bot._worth(engine, s))
        bid = None if high is None else SimpleNamespace(team_id=high[0], amount=high[1])
        auction = SimpleNamespace(id=1, store_id=best, ends_at_ms=100_000, high_bid=bid, status="OPEN")
        engine.auction_rounds = {1: auction}
        engine.phase = "AUCTION"
        return engine, bot, auction

    def _bid_at(self, engine, bot, left):
        engine.now_ms = 100_000 - left
        return bot.decide_auction(engine)[1]

    def test_winner_raises_in_small_steps_not_to_the_cap(self):
        engine, bot, _ = self._live_round(high=(5, 90_000))
        self.assertEqual((bot.cfg["timing"], bot.avoid_teams), ("snipe", {3}))
        self.assertIsNone(self._bid_at(engine, bot, 3000))  # too early
        self.assertEqual(self._bid_at(engine, bot, 1500), 91_500)
        self.assertIsNone(self._bid_at(engine, bot, 600))  # waiting for the last answer
        self.assertEqual(self._bid_at(engine, bot, 350), 91_500)

    def test_winner_stops_at_the_cap_and_when_it_leads(self):
        engine, bot, auction = self._live_round(high=(5, 94_000))
        self.assertEqual(self._bid_at(engine, bot, 350), 95_000)
        auction.high_bid = SimpleNamespace(team_id=5, amount=95_000)
        self.assertIsNone(self._bid_at(engine, bot, 300))
        auction.high_bid = SimpleNamespace(team_id=0, amount=1500)
        self.assertIsNone(self._bid_at(engine, bot, 300))

    def test_winner_takes_a_second_store_nobody_wants(self):
        engine, bot, auction = self._live_round()
        mine = next(s.id for s in engine.map.stores
                    if s.zone_ids and not set(s.zone_ids) & set(engine.map.stores[auction.store_id].zone_ids))
        engine.teams[0].owned_stores = {mine}
        engine.teams[0].balance = 5000
        engine.store_owner[mine] = 0
        self.assertEqual(self._bid_at(engine, bot, 1500), 1500)

    def test_winner_looks_again_after_being_outbid(self):
        engine, bot, auction = self._live_round(high=(5, 1000))
        engine.now_ms = 100_000 - 5000
        self.assertEqual(bot.wake_in(engine), 0.03)
        self.assertFalse(bot.auction_due(engine))
        engine.now_ms = 100_000 - 1400
        self.assertTrue(bot.auction_due(engine))
        self.assertFalse(bot.auction_due(engine))  # one decision per state
        auction.high_bid = SimpleNamespace(team_id=5, amount=3000)
        self.assertTrue(bot.auction_due(engine))  # outbid: look again
        auction.status = "CLOSED"
        self.assertEqual(bot.wake_in(engine), 0.2)


if __name__ == "__main__":
    unittest.main()
