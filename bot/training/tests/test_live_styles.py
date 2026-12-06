"""The bots built from the practice-server logs play a full game and end with a store and supply."""
import json
import random
import unittest
from pathlib import Path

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

    def test_winner_snipes_in_a_live_game_even_with_no_snipe(self):
        bot = STYLES["winner"](0)
        bot.configure_open_bidding(True, {3})
        self.assertEqual((bot.cfg["timing"], bot.cfg["snipe_ms"], bot.avoid_teams), ("snipe", 700, {3}))


if __name__ == "__main__":
    unittest.main()
