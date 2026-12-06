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

    def test_winner_waits_for_a_top_store_and_pays_for_it(self):
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        bot.cfg.update(first_max=0.925, keep=0)  # the step rules alone
        stores = sorted((s.id for s in engine.map.stores if s.zone_ids), key=lambda s: -bot._worth(engine, s))
        top, rest = stores[0], [s for s in stores[3:] if bot._worth(engine, stores[0]) >= 1.5 * bot._worth(engine, s)]
        # a good but not top store while the best one is still to come: keep the cash
        self.assertEqual(bot._cap(engine, type("Round", (), {"store_id": rest[0]}), set(), set(stores) - {rest[0]}),
                         (0, False))
        # the best one itself: the elite cap, or less while one almost as good is still to come
        twin = any(bot._worth(engine, s) >= 0.85 * bot._worth(engine, top) for s in stores[1:])
        self.assertEqual(bot._cap(engine, type("Round", (), {"store_id": top}), set(), set(stores[1:])),
                         (92_500, False))
        weaker = {s for s in stores if bot._worth(engine, s) < 0.85 * bot._worth(engine, top)}
        self.assertEqual(bot._cap(engine, type("Round", (), {"store_id": top}), set(), weaker), (92_500, False))

    def test_winner_raises_its_price_while_the_rating_holds(self):
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        sid = next(s.id for s in engine.map.stores if s.zone_ids)
        if not bot.cfg["lift_step"]:
            bot.cfg.update(lift_step=0.01, lift_max=1.3)
        engine.store_rating[sid] = 5.0
        for t in range(1, 6):
            engine.tick = t
            bot._lift_for(engine, sid)
        self.assertAlmostEqual(bot._lift[sid], (1 + bot.cfg["lift_step"]) ** 5)
        engine.store_rating[sid] = bot.cfg["target_rating"] - 1
        for t in range(6, 60):
            engine.tick = t
            bot._lift_for(engine, sid)
        self.assertEqual(bot._lift[sid], 1.0)

    def test_winner_keeps_the_second_slot_for_a_better_cheap_store(self):
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        stores = sorted((s.id for s in engine.map.stores if s.zone_ids), key=lambda s: bot._worth(engine, s))
        first, weak = stores[-1], stores[0]
        engine.store_owner[first] = 0
        for team in engine.teams.values():
            team.owned_stores = {first} if team.id == 0 else {99}  # everyone has a store
        rest = set(stores[1:-1])
        self.assertEqual(bot._cap(engine, type("Round", (), {"store_id": weak}), {first}, rest), (0, False))
        self.assertGreater(bot._cap(engine, type("Round", (), {"store_id": weak}), {first}, set(stores[1:3]))[0], 0)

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

    def test_winner_pays_at_most_72k_for_a_first_store_and_keeps_10k(self):
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        bot.cfg.update(first_max=0.72, keep=10_000)  # off live since 04:14 UTC; the rule itself still works
        stores = sorted((s.id for s in engine.map.stores if s.zone_ids), key=lambda s: -bot._worth(engine, s))
        self.assertEqual(bot._cap(engine, type("Round", (), {"store_id": stores[0]}), set(), set(stores[1:]))[0],
                         72_000)
        engine.teams[0].balance = 30_000
        engine.store_owner[stores[0]] = 0
        engine.teams[0].owned_stores = {stores[0]}
        cap = bot._cap(engine, type("Round", (), {"store_id": stores[5]}), {stores[0]}, set(stores[6:9]))[0]
        self.assertLessEqual(cap, 20_000)

    def _live_round(self, high=None):
        """A live winner and the best store of the map on sale; set engine.now_ms to ends_at_ms - left."""
        engine = Engine(load_runtime_map(json.loads(MAP.read_text())), list(range(20)),
                        starting_balance=100_000, playing_ticks=500, rng=random.Random(1))
        bot = STYLES["winner"](0)
        bot.configure_open_bidding(True, {3})
        bot.cfg["twin_share"] = 9.0
        bot.cfg.update(first_max=0.925, keep=0)  # these tests are about the steps: no twin to wait for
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
        self.assertEqual(self._bid_at(engine, bot, 350), 92_500)  # top store: the last answer is the cap

    def test_winner_last_bid_on_a_top_store_reads_the_rivals(self):
        engine, bot, _ = self._live_round(high=(5, 60_000))
        bot.rival_names = {i: f"t{i}" for i in engine.teams}
        for tid, team in engine.teams.items():
            if tid != 0:
                team.balance = 9_000  # everyone already paid for a store
        self.assertEqual(self._bid_at(engine, bot, 350), 61_500)  # nobody can send more: leader + step
        bot.rival_names[7] = "π"  # six real games, never over exactly 70000
        engine.teams[7].balance = 100_000
        self.assertEqual(self._bid_at(engine, bot, 340), 70_001)
        bot.rival_names[7] = "nobody we know"  # unknown name: all its cash, so the cap
        self.assertEqual(self._bid_at(engine, bot, 330), 92_500)
        bot.rival_names[7] = "Sniper"  # our own apex bot: not a threat
        self.assertEqual(self._bid_at(engine, bot, 320), 61_500)

    def test_winner_stops_at_the_cap_and_when_it_leads(self):
        engine, bot, auction = self._live_round(high=(5, 92_000))
        self.assertEqual(self._bid_at(engine, bot, 350), 92_500)
        auction.high_bid = SimpleNamespace(team_id=5, amount=92_500)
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
