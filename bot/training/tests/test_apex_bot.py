"""Unit and integration tests for ApexBot v2."""
from __future__ import annotations

import json
import math
from pathlib import Path
import random
import unittest

from bot.training.simulator.apex_bot import ApexBot, _best_price, _customers_for_rating, _willing
from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import GameMap, Store, Supplier, Zone, load_map, load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tournament.common import BACKGROUND_STYLES, Game
from bot.training.tune_es import _play

PRACTICE_MAP_PATH = Path(__file__).parents[3] / "openspec/changes/catalog-strategies/real-field/map.json"


def _make_synthetic_map() -> GameMap:
    """Small deterministic map: 4 zones, 6 stores (2 two-zone non-overlapping, 4 one-zone)."""
    stores = [
        Store(0, "S0_2z_A", 400, [0, 1]),
        Store(1, "S1_2z_B", 400, [2, 3]),
        Store(2, "S2_1z_Z0", 300, [0]),
        Store(3, "S3_1z_Z1", 300, [1]),
        Store(4, "S4_1z_Z2", 300, [2]),
        Store(5, "S5_1z_Z3", 300, [3]),
    ]
    zones = [
        Zone(0, "Z0", 400, [0, 2]),
        Zone(1, "Z1", 400, [0, 3]),
        Zone(2, "Z2", 400, [1, 4]),
        Zone(3, "Z3", 400, [1, 5]),
    ]
    suppliers = [
        Supplier(0, "SupCheap", 18, 600),
        Supplier(1, "SupMid", 22, 600),
        Supplier(2, "SupHigh", 24, 600),
    ]
    return GameMap(zones=zones, stores=stores, suppliers=suppliers)


def _enter_playing(engine: Engine) -> None:
    """Close any remaining auction rounds so engine enters PLAYING."""
    engine.phase = PLAYING
    engine.tick = 0
    for r in engine.auction_rounds.values():
        r.status = "CLOSED"


class ApexBotUnitTests(unittest.TestCase):
    def test_registration_and_interface_methods(self):
        self.assertIn("apex", STYLES)
        self.assertIs(STYLES["apex"], ApexBot)
        bot = STYLES["apex"](0)
        self.assertFalse(bot.open_bidding)
        bot.set_avoid_teams([1, 2])
        self.assertEqual(bot.avoid_teams, {1, 2})
        bot.set_open_bidding()
        self.assertTrue(bot.open_bidding)
        self.assertEqual(bot.avoid_teams, {1, 2})
        bot.configure_open_bidding(no_snipe=False, avoid_teams=[3])
        self.assertFalse(bot.open_bidding)
        self.assertEqual(bot.avoid_teams, {3})
        bot.reset()
        self.assertEqual(bot._prev_rating, {})

    def test_avoid_teams_prevents_outbidding(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1, 2], starting_balance=100_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        r = engine.open_rounds[0]
        engine.submit_bid(1, r.id, 1000)
        engine.now_ms = r.ends_at_ms - 500

        bot = ApexBot(0)
        bot.set_avoid_teams([1])
        sid, amount = bot.decide_auction(engine)
        self.assertEqual(sid, 0)
        self.assertIsNone(amount)

    def test_snipe_default_waits_and_open_bidding_jumps_fast(self):
        gmap = _make_synthetic_map()
        engine = Engine(
            gmap, [0, 1], starting_balance=100_000, playing_ticks=500,
            auction_order=[0, 1, 2, 3, 4, 5],
            rules=GameRules(auction_round_duration_ms=10_000, auction_bid_cooldown_ms=500),
        )
        r = engine.open_rounds[0]

        # Default snipe mode waits until <= 1200ms left
        snipe_bot = ApexBot(0)
        _, early_bid = snipe_bot.decide_auction(engine)
        self.assertIsNone(early_bid)
        engine.now_ms = r.ends_at_ms - 1000
        _, late_bid = snipe_bot.decide_auction(engine)
        self.assertIsNotNone(late_bid)

        # --no-snipe open bidding bids immediately and reaches cap in <= 5 bids
        engine2 = Engine(
            gmap, [0, 1], starting_balance=100_000, playing_ticks=500,
            auction_order=[0, 1, 2, 3, 4, 5],
            rules=GameRules(auction_round_duration_ms=10_000, auction_bid_cooldown_ms=500),
        )
        r2 = engine2.open_rounds[0]
        open_bot = ApexBot(0)
        open_bot.set_open_bidding(True)

        bids_made = []
        for step in range(5):
            _, amount = open_bot.decide_auction(engine2)
            self.assertIsNotNone(amount)
            bids_made.append(amount)
            self.assertTrue(engine2.submit_bid(0, r2.id, amount))
            if step < 4:
                engine2.advance_auction(500)
                if r2.high_bid and r2.high_bid.amount < 68_000:
                    engine2.submit_bid(1, r2.id, r2.high_bid.amount + 200)
                engine2.advance_auction(500)

        self.assertGreaterEqual(bids_made[0], 30_000)  # strong opening prevents cheap snipe
        self.assertGreater(bids_made[-1], 55_000)
        self.assertLessEqual(len(bids_made), 5)

    def test_slot1_skips_1z_when_safe_then_bids_on_dnq_and_last_chance(self):
        gmap = _make_synthetic_map()
        bot = ApexBot(0)
        bot.set_open_bidding(True)

        # 2 teams, 6 stores (scarcity=3.0 >= 1.75): rem_2z=2, rem_total=6 > 2+3 -> skip 1z
        engine = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=500, auction_order=[2, 3, 4, 5, 0, 1])
        _, amount = bot.decide_auction(engine)
        self.assertIsNone(amount)

        # 3 teams, 6 stores (scarcity=2.0): rem_total=6 <= storeless(3)+3 -> DNQ danger value-bounded (no 95k blow)
        engine2 = Engine(gmap, [0, 1, 2], starting_balance=100_000, playing_ticks=500, auction_order=[2, 3, 4, 5, 0, 1])
        _, amount_dnq = bot.decide_auction(engine2)
        self.assertIsNotNone(amount_dnq)
        self.assertLessEqual(amount_dnq, 55_000)
        self.assertLess(amount_dnq, 30_000)  # stepped open at tleft=10s

        # Close 3 stores -> 3 remaining for 3 storeless teams (rem_total=3 <= storeless=3 => genuine last_chance)
        for _ in range(3):
            engine2.step_auction_round({})
        # At tleft=10s, open bidding steps (0.40 * 95_000 = 38_000), never blowing 95k in one opening bid
        _, amount_last_early = bot.decide_auction(engine2)
        self.assertLess(amount_last_early, 95_000)
        # Near deadline (tleft <= 2500ms), jumps straight to 95_000
        engine2.now_ms = engine2.open_rounds[0].ends_at_ms - 2000
        _, amount_last_late = bot.decide_auction(engine2)
        self.assertEqual(amount_last_late, 95_000)

    def test_horizon_scaling_and_scarcity_slot2_1z_uncapped(self):
        gmap = _make_synthetic_map()
        bot = ApexBot(0)
        bot.set_open_bidding(True)

        eng_500 = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        eng_100 = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=100, auction_order=[0, 1, 2, 3, 4, 5])
        eng_500.now_ms = eng_500.open_rounds[0].ends_at_ms - 1000
        eng_100.now_ms = eng_100.open_rounds[0].ends_at_ms - 1000
        _, cap_500 = bot.decide_auction(eng_500)
        _, cap_100 = bot.decide_auction(eng_100)
        self.assertIsNotNone(cap_500)
        self.assertIsNotNone(cap_100)
        self.assertLess(cap_100, cap_500)
        self.assertLessEqual(cap_500, 72_000)

        # Scarce lobby (4 teams, 6 stores => scarcity=1.5 < 1.75): Slot-2 non-overlapping 1z bids > 14_000 immediately
        eng_scarce = Engine(gmap, [0, 1, 2, 3], starting_balance=100_000, playing_ticks=500, auction_order=[4, 0, 1, 2, 3, 5])
        eng_scarce.teams[0].owned_stores.add(2)  # zone 0; store 4 is zone 2 (non-overlapping 1z)
        eng_scarce.store_owner[2] = 0
        eng_scarce.now_ms = eng_scarce.open_rounds[0].ends_at_ms - 1000
        _, bid_1z_scarce = bot.decide_auction(eng_scarce)
        self.assertIsNotNone(bid_1z_scarce)
        self.assertGreater(bid_1z_scarce, 14_000)

    def test_slot2_prefers_non_overlapping_2z_over_overlapping(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1, 2], starting_balance=100_000, playing_ticks=500, auction_order=[0, 1, 3, 4, 5, 2])
        engine.teams[0].owned_stores.add(2)
        engine.store_owner[2] = 0
        bot = ApexBot(0)
        bot.set_open_bidding(True)
        engine.now_ms = engine.open_rounds[0].ends_at_ms - 1000
        _, bid_overlap = bot.decide_auction(engine)

        engine2 = Engine(gmap, [0, 1, 2], starting_balance=100_000, playing_ticks=500, auction_order=[1, 0, 3, 4, 5, 2])
        engine2.teams[0].owned_stores.add(2)
        engine2.store_owner[2] = 0
        engine2.now_ms = engine2.open_rounds[0].ends_at_ms - 1000
        _, bid_non_overlap = bot.decide_auction(engine2)

        self.assertIsNotNone(bid_non_overlap)
        self.assertGreater(bid_non_overlap, bid_overlap or 0)

    def test_short_horizon_uses_p_opt_and_climber_war_abort(self):
        gmap = _make_synthetic_map()
        # T <= 150 targets p_opt directly
        eng_short = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=100, auction_order=[0, 1, 2, 3, 4, 5])
        eng_short.teams[0].owned_stores.add(0)
        eng_short.store_owner[0] = 0
        eng_short.teams[1].owned_stores.add(2)
        eng_short.store_owner[2] = 1
        _enter_playing(eng_short)
        eng_short.store_stock[0] = 400
        bot_short = ApexBot(0)
        bot_short.act_playing(eng_short)
        expected_p_opt = _best_price(eng_short, _customers_for_rating(eng_short, 0), 18.0, 400)
        self.assertEqual(eng_short.store_price[0], expected_p_opt)

        # T > 150 climber price-war abort when zone_avg <= 0.48 * R and rating < 4.5
        eng_long = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        eng_long.teams[0].owned_stores.add(0)
        eng_long.store_owner[0] = 0
        eng_long.teams[1].owned_stores.update({2, 3})
        eng_long.store_owner[2] = 1
        eng_long.store_owner[3] = 1
        _enter_playing(eng_long)
        bot_long = ApexBot(0)
        R = eng_long._reservation_price
        bot_long._zone_avg_est[0] = 0.44 * R
        eng_long.store_stock[0] = 400
        bot_long.act_playing(eng_long)
        self.assertGreaterEqual(eng_long.store_price[0], max(27, int(0.52 * R)))

    def test_closed_loop_zone_avg_inference_and_stockout_guard(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        engine.teams[0].owned_stores.add(0)
        engine.store_owner[0] = 0
        engine.teams[1].owned_stores.update({2, 3})
        engine.store_owner[2] = 1
        engine.store_owner[3] = 1
        _enter_playing(engine)

        bot = ApexBot(0)
        bot.act_playing(engine)  # tick 0 stock=0 -> shield ceil(R)
        self.assertEqual(engine.store_price[0], math.ceil(engine._reservation_price))

        # Tick 1 with stock=500: rival sells at 32 -> bot infers zone_avg ~32 without shielded tick distortion
        engine.store_stock[0] = 500
        engine.store_stock[2] = 500
        engine.store_stock[3] = 500
        engine.set_price(1, 2, 32)
        engine.set_price(1, 3, 32)
        engine.step_tick()
        bot.act_playing(engine)
        initial_est = bot._zone_avg_est[0]

        for _ in range(3):
            engine.store_stock[0] = 500
            engine.store_stock[2] = 500
            engine.store_stock[3] = 500
            engine.step_tick()
            bot.act_playing(engine)
        self.assertLess(bot._zone_avg_est[0], initial_est)

        # Single-seller tick (rivals stocked out -> price_adj == 0) must not pull zone_avg_est down
        est_before = bot._zone_avg_est[0]
        bot._prev_price[0] = int(0.85 * est_before)
        bot._prev_rating[0] = 3.5
        bot._prev_shielded[0] = False
        engine.store_rating[0] = 3.5 + 0.004  # price_adj == 0.0
        engine.store_stock[0] = 500
        bot._update_zone_avg(engine, 0, is_monopoly=False)
        self.assertEqual(bot._zone_avg_est[0], est_before)

    def test_steady_state_supply_caps_overflow_and_1tick_queued_cancel(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1], starting_balance=500_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        # Store 2 (1-zone Z0 pop=400, shelf=300): demand at p_opt is ~210 < shelf, stock=200 >= 0.40*shelf and >= 0.75*demand
        engine.teams[0].owned_stores.add(2)
        engine.store_owner[2] = 0
        _enter_playing(engine)

        # Stock >= 0.40 * shelf => new order capped at <= ceil(demand * 1.06)
        engine.store_stock[2] = 200
        bot = ApexBot(0)
        bot.act_playing(engine)
        demand = _willing(engine, _customers_for_rating(engine, 2), engine.store_price[2])
        signed = [c for c in engine.teams[0].contracts.values() if c.store_id == 2]
        self.assertTrue(signed)
        self.assertLessEqual(sum(c.quantity_per_tick for c in signed), math.ceil(demand * 1.06))

        # 1-tick QUEUED cancel: t > submitted_tick cancels immediately on tick 1 and blacklists supplier
        engine2 = Engine(gmap, [0, 1], starting_balance=200_000, playing_ticks=100, auction_order=[0, 1, 2, 3, 4, 5])
        engine2.teams[0].owned_stores.add(0)
        engine2.store_owner[0] = 0
        _enter_playing(engine2)
        cid = engine2.sign_contract(0, 0, 0, 120, 18, 10)
        self.assertIsNotNone(cid)
        engine2.tick = 1
        bot2 = ApexBot(0)
        bot2.act_playing(engine2)
        self.assertEqual(engine2.teams[0].contracts[cid].status, "CANCELLED")
        self.assertEqual(bot2._bad_suppliers[0], 3)

    def test_multi_store_budget_split_and_endgame_cutoff(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0], starting_balance=16_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        engine.teams[0].owned_stores.update({0, 1})
        engine.store_owner[0] = 0
        engine.store_owner[1] = 0
        _enter_playing(engine)

        bot = ApexBot(0)
        bot.act_playing(engine)
        contracts = list(engine.teams[0].contracts.values())
        self.assertEqual({c.store_id for c in contracts}, {0, 1})
        self.assertTrue(all(c.duration_ticks == 4 for c in contracts))

        # Endgame cutoff: ticks_left <= 2 -> must NOT sign new contracts
        engine2 = Engine(gmap, [0], starting_balance=100_000, playing_ticks=100, auction_order=[0, 1, 2, 3, 4, 5])
        engine2.teams[0].owned_stores.add(0)
        engine2.store_owner[0] = 0
        _enter_playing(engine2)
        engine2.tick = 98
        ApexBot(0).act_playing(engine2)
        self.assertEqual(len(engine2.teams[0].contracts), 0)


class ApexBotIntegrationTests(unittest.TestCase):
    def _run_checked_game(self, game_map: GameMap, playing_ticks: int, seed: int) -> tuple[Engine, int]:
        rng = random.Random(seed)
        names = ["apex"] + [BACKGROUND_STYLES[(i + seed) % len(BACKGROUND_STYLES)] for i in range(19)]
        rng.shuffle(names)
        engine = Engine(
            game_map, list(range(20)), starting_balance=100_000, playing_ticks=playing_ticks, rng=rng,
            rules=GameRules(auction_round_duration_ms=10_000),
        )
        bots = [STYLES[n](i) for i, n in enumerate(names)]
        me = names.index("apex")

        sign, price, cancel = engine.sign_contract, engine.set_price, engine.cancel_contract

        def checked_sign(team, store, supplier, quantity, offered, duration):
            if team == me:
                free = game_map.suppliers[supplier].capacity_per_tick - engine.supplier_used_capacity[supplier]
                self.assertLessEqual(quantity, free, "apex exceeded free supplier capacity")
            res = sign(team, store, supplier, quantity, offered, duration)
            if team == me:
                self.assertIsNotNone(res, "apex contract was rejected")
            return res

        def checked_price(team, store, value):
            res = price(team, store, value)
            if team == me:
                self.assertTrue(res, f"apex price {value!r} was rejected")
            return res

        def checked_cancel(team, contract):
            res = cancel(team, contract)
            if team == me:
                self.assertIsNotNone(res, "apex cancel was rejected")
            return res

        engine.sign_contract, engine.set_price, engine.cancel_contract = checked_sign, checked_price, checked_cancel
        while engine.phase == AUCTION:
            requests = []
            for bot in bots:
                store, amount = bot.decide_auction(engine)
                auction = engine.round_for_store(store)
                if auction and amount is not None:
                    requests.append((bot.team_id, auction.id, amount))
            rng.shuffle(requests)
            for team_id, round_id, amount in requests:
                ok = engine.submit_bid(team_id, round_id, amount)
                if team_id == me and not ok:
                    self.assertIn(engine.last_bid_error, ("BID_TOO_LOW",))
            engine.advance_auction(1000)
        while engine.phase == PLAYING:
            for bot in bots:
                bot.act_playing(engine)
            engine.step_tick()
        return engine, me

    def test_default_map_and_interface_bot_qualify(self):
        default_map = load_map()
        qualified = 0
        for seed in range(10):
            engine, me = self._run_checked_game(default_map, playing_ticks=100, seed=seed)
            qualified += bool(engine.teams[me].owned_stores)
        self.assertGreaterEqual(qualified, 9)

        specs = ["rule:apex"] + [f"rule:{BACKGROUND_STYLES[i % len(BACKGROUND_STYLES)]}" for i in range(19)]
        e = Game(7, specs, playing_ticks=100).run()
        self.assertTrue(e.teams[0].owned_stores)
        self.assertGreater(e.teams[0].total_revenue, 0)

    def test_practice_map_and_random_map(self):
        if PRACTICE_MAP_PATH.exists():
            pmap = load_runtime_map(json.loads(PRACTICE_MAP_PATH.read_text()))
            engine, me = self._run_checked_game(pmap, playing_ticks=200, seed=42)
            self.assertTrue(engine.teams[me].owned_stores)
            self.assertGreater(engine.teams[me].total_revenue, 0)

        rmap = random_map(random.Random(3), 20)
        bots = [STYLES["apex"](0)] + [STYLES[BACKGROUND_STYLES[i % len(BACKGROUND_STYLES)]](i + 1) for i in range(19)]
        engine = Engine(rmap, list(range(20)), starting_balance=100_000, playing_ticks=50, rng=random.Random(1))
        _play(engine, bots)
        self.assertTrue(engine.teams[0].owned_stores)
        self.assertGreaterEqual(engine.teams[0].balance, 0)


if __name__ == "__main__":
    unittest.main()
