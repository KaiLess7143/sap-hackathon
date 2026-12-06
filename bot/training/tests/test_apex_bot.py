"""Unit and integration tests for ApexBot v3."""
from __future__ import annotations

import json
import math
from pathlib import Path
import random
import unittest

from bot.training.simulator.apex_bot import ApexBot, must_win_amount, _best_price, _customers_for_rating, _willing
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
        self.assertTrue(bot.live_auction)
        self.assertFalse(bot.open_bidding)
        self.assertEqual(bot.avoid_teams, {3})
        bot.reset()
        self.assertEqual(bot._prev_rating, {})
        self.assertEqual(bot._looked, set())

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
            if r2.high_bid and r2.high_bid.team_id == 0 and r2.high_bid.amount >= 68_000:
                break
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
        self.assertGreater(bids_made[-1], 68_000)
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

    def test_must_win_amount_and_storeless_endgame_bid(self):
        self.assertEqual(must_win_amount(100_000, 0, False), 10_000)
        self.assertEqual(must_win_amount(100_000, 40_000, False), 46_000)
        self.assertEqual(must_win_amount(100_000, 2_000, False), 10_000)
        self.assertEqual(must_win_amount(30_000, 40_000, False), 25_000)
        self.assertEqual(must_win_amount(100_000, 1, True), 95_000)
        bot = ApexBot(0)
        bot.set_open_bidding(True)
        engine = Engine(_make_synthetic_map(), [0, 1], starting_balance=100_000, playing_ticks=500,
                        auction_order=[2, 3, 4, 5, 0, 1])
        for _ in range(5):
            engine.step_auction_round({})
        self.assertEqual(len(engine.open_rounds), 1)
        engine.now_ms = engine.open_rounds[0].ends_at_ms - 2000
        sid, amount = bot.decide_auction(engine)  # last round, no store -> all in
        self.assertEqual(sid, engine.open_rounds[0].store_id)
        self.assertEqual(amount, 95_000)

    def test_no_last_chance_in_first_rounds(self):
        bot = ApexBot(0)
        bot.set_open_bidding(True)
        engine = Engine(_make_synthetic_map(), [0, 1, 2, 3, 4, 5], starting_balance=100_000, playing_ticks=500,
                        auction_order=[2, 3, 4, 5, 0, 1])
        engine.now_ms = engine.open_rounds[0].ends_at_ms - 2000
        _, amount = bot.decide_auction(engine)  # rem_total 6 <= storeless 6 but nothing closed yet
        self.assertLess(amount or 0, 95_000)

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
        self.assertLessEqual(cap_500, 85_000)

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

    def test_short_horizon_and_kappa_ramp_climber_resistance(self):
        gmap = _make_synthetic_map()
        # T <= 180 targets zone_avg_est floored at 0.53*R, then ramps to p_opt in final 20%
        eng_short = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=100, auction_order=[0, 1, 2, 3, 4, 5])
        eng_short.teams[0].owned_stores.add(0)
        eng_short.store_owner[0] = 0
        eng_short.teams[1].owned_stores.add(2)
        eng_short.store_owner[2] = 1
        _enter_playing(eng_short)
        eng_short.store_stock[0] = 400
        bot_short = ApexBot(0)
        bot_short.act_playing(eng_short)
        R_short = eng_short._reservation_price
        expected_p_opt = _best_price(eng_short, _customers_for_rating(eng_short, 0), 18.0, 400)
        self.assertGreaterEqual(eng_short.store_price[0], int(round(0.53 * R_short)))
        self.assertLessEqual(eng_short.store_price[0], expected_p_opt)
        eng_short.tick = 95
        bot_short.act_playing(eng_short)
        self.assertEqual(eng_short.store_price[0], expected_p_opt)

        # T > 180 kappa-ramp holds floor >= p_ramp even against $27-29 climbers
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
        eng_long.tick = 250
        bot_long.act_playing(eng_long)
        p_ramp_mid = int(round(R * (0.50 + 0.075 * 0.5)))
        self.assertGreaterEqual(eng_long.store_price[0], p_ramp_mid)

        # Emergency rating recovery (<2.85 until >=3.05), high-rating harvest (4.65->5.0), and endgame ramp
        eng_long.store_rating[0] = 2.75
        bot_long._zone_avg_est[0] = 0.46 * R
        bot_long.act_playing(eng_long)
        self.assertLess(eng_long.store_price[0], p_ramp_mid)
        eng_long.store_rating[0] = 4.65
        bot_long._zone_avg_est[0] = 35.0
        bot_long.act_playing(eng_long)
        p_465 = eng_long.store_price[0]
        eng_long.store_rating[0] = 5.0
        bot_long._zone_avg_est[0] = 35.0
        bot_long.act_playing(eng_long)
        self.assertGreater(eng_long.store_price[0], p_465)

        eng_long.tick = 475
        bot_long.act_playing(eng_long)
        p_opt_long = _best_price(eng_long, _customers_for_rating(eng_long, 0), 18.0, 400)
        self.assertEqual(eng_long.store_price[0], p_opt_long)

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

    def test_steady_state_supply_zero_overflow_and_4tick_queued_cancel(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1], starting_balance=500_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        # Store 2 (1-zone Z0 pop=400, shelf=300): stock=200 < 0.80*shelf, no incoming yet
        engine.teams[0].owned_stores.add(2)
        engine.store_owner[2] = 0
        _enter_playing(engine)

        # Stock >= 0.40 * shelf => new order capped at <= ceil(demand * 1.06), min_d >= 10, <= 35 before t=100
        engine.store_stock[2] = 200
        bot = ApexBot(0)
        bot.act_playing(engine)
        # supply is sized on demand at the base target; the live price is now raised on shortage
        cust = _customers_for_rating(engine, 2)
        base = bot._choose_price(engine, 2, cust, float(engine._min_supplier_price), 10**6)[1]
        demand = _willing(engine, cust, base)
        signed = [c for c in engine.teams[0].contracts.values() if c.store_id == 2]
        self.assertTrue(signed)
        self.assertLessEqual(sum(c.quantity_per_tick for c in signed), math.ceil(demand * 1.06))
        self.assertTrue(all(10 <= c.duration_ticks <= 35 for c in signed))

        # Zero-overflow price clearance guard: stock + inc_active > shelf - 4 lowers price to clear stock
        engine_clr = Engine(gmap, [0, 1], starting_balance=500_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        engine_clr.teams[0].owned_stores.add(2)
        engine_clr.store_owner[2] = 0
        engine_clr.teams[1].owned_stores.add(0)
        engine_clr.store_owner[0] = 1
        _enter_playing(engine_clr)
        engine_clr.tick = 10
        cid_act = engine_clr.sign_contract(0, 2, 0, 150, 18, 20)
        c_act = engine_clr.teams[0].contracts[cid_act]
        c_act.status = "ACTIVE"
        c_act.start_tick = 1
        engine_clr.store_stock[2] = 240  # 240 + 150 = 390 > 300 - 4 => need_sell = 100
        bot_clr = ApexBot(0)
        bot_clr.act_playing(engine_clr)
        customers_clr = _customers_for_rating(engine_clr, 2)
        self.assertGreaterEqual(_willing(engine_clr, customers_clr, engine_clr.store_price[2]), 100)

        # No 1-tick QUEUED cancel; only cancels when stuck >= 4 ticks AND stock < demand
        engine2 = Engine(gmap, [0, 1], starting_balance=200_000, playing_ticks=100, auction_order=[0, 1, 2, 3, 4, 5])
        engine2.teams[0].owned_stores.add(0)
        engine2.store_owner[0] = 0
        _enter_playing(engine2)
        cid = engine2.sign_contract(0, 0, 0, 120, 18, 10)
        self.assertIsNotNone(cid)
        bot2 = ApexBot(0)
        engine2.tick = 1
        bot2.act_playing(engine2)
        self.assertEqual(engine2.teams[0].contracts[cid].status, "QUEUED")
        engine2.tick = 4
        bot2.act_playing(engine2)
        self.assertEqual(engine2.teams[0].contracts[cid].status, "CANCELLED")
        self.assertEqual(bot2._bad_suppliers[0], 6)

    def test_empty_shield_only_early_and_congested_supplier_premium_and_cap(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1], starting_balance=200_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        engine.teams[0].owned_stores.add(0)
        engine.store_owner[0] = 0
        engine.teams[1].owned_stores.add(2)
        engine.store_owner[2] = 1
        _enter_playing(engine)
        bot = ApexBot(0)

        # Tick 1 empty shelf shields at ceil(R); tick 10 empty shelf does NOT spike to ceil(R)
        engine.tick = 1
        bot.act_playing(engine)
        self.assertEqual(engine.store_price[0], math.ceil(engine._reservation_price))
        engine.tick = 10
        engine.store_stock[0] = 0
        bot.act_playing(engine)
        self.assertLess(engine.store_price[0], math.ceil(engine._reservation_price))

        # Congested cheapest supplier (util > 0.55) gets price bump AND duration capped at <= 20
        engine.supplier_used_capacity[0] = 480  # 480/600 = 0.80 > 0.75
        engine.tick = 120
        bot.act_playing(engine)
        new_c = [c for c in engine.teams[0].contracts.values() if c.submitted_tick == 120]
        self.assertTrue(new_c)
        self.assertEqual(new_c[0].supplier_id, 0)
        self.assertEqual(new_c[0].offered_price, 20)  # 18 + 2
        self.assertLessEqual(new_c[0].duration_ticks, 20)

    def test_full_cheap_supplier_spills_to_next_supplier(self):
        gmap = _make_synthetic_map()
        engine = Engine(gmap, [0, 1], starting_balance=200_000, playing_ticks=500, auction_order=[0, 1, 2, 3, 4, 5])
        engine.teams[0].owned_stores.add(0)
        engine.store_owner[0] = 0
        engine.teams[1].owned_stores.add(2)
        engine.store_owner[2] = 1
        _enter_playing(engine)
        bot = ApexBot(0)
        engine.tick = 1
        bot.act_playing(engine)
        engine.supplier_used_capacity[0] = 600  # cheapest full
        engine.store_stock[0] = 0
        engine.tick = 120
        bot.act_playing(engine)
        new_c = [c for c in engine.teams[0].contracts.values() if c.submitted_tick == 120]
        self.assertTrue(new_c)
        self.assertTrue(all(c.supplier_id != 0 for c in new_c))
        self.assertTrue(all(c.offered_price <= 24 for c in new_c))

    def test_multizone_skip_rival_cash_cap_and_live_auction_timing(self):
        # Multizone 6z map: skip 1z/2z stores while 6z mega store remains unauctioned
        zones = [Zone(z, f"Z{z}", 500, []) for z in range(6)]
        stores = [Store(0, "Mega6z", 1200, list(range(6)))]
        for z in range(6):
            zones[z].store_ids.append(0)
        for s in range(1, 9):
            zids = [s % 6, (s + 1) % 6]
            stores.append(Store(s, f"S{s}", 400, zids))
            for z in zids:
                zones[z].store_ids.append(s)
        mz_map = GameMap(zones=zones, stores=stores, suppliers=[Supplier(0, "Sup", 18, 2000)])
        eng = Engine(
            mz_map, [0, 1], starting_balance=100_000, playing_ticks=500,
            auction_order=[1, 2, 3, 4, 5, 6, 7, 8, 0],
            rules=GameRules(auction_round_duration_ms=10_000, auction_bid_cooldown_ms=500),
        )
        bot = ApexBot(0)
        bot.configure_open_bidding(no_snipe=False, avoid_teams=())
        self.assertEqual(bot.wake_in(eng), 0.03)
        r = eng.open_rounds[0]

        # Too early (>1300ms left): auction_due is False
        eng.now_ms = r.ends_at_ms - 5000
        self.assertFalse(bot.auction_due(eng))

        # Step window [820, 1300] on weak 2z store while 6z remains -> skips (bid=None)
        eng.now_ms = r.ends_at_ms - 1200
        self.assertTrue(bot.auction_due(eng))
        _, bid_weak = bot.decide_auction(eng)
        # v3.2: step stage now probes non-anchor stores at min bid (cheap uncontested grab); old test expected a skip.
        self.assertEqual(bid_weak, 1)

        # Advance to Mega6z round: priority store stays silent in "step", then fires rival-capped cap in "last"
        for _ in range(8):
            eng.step_auction_round({})
        r_mega = eng.open_rounds[0]
        self.assertEqual(r_mega.store_id, 0)
        eng.submit_bid(1, r_mega.id, 40_000)
        eng.teams[1].balance = 78_000  # rival-cash cap should cap us at <= 78_100

        eng.now_ms = r_mega.ends_at_ms - 1200
        self.assertTrue(bot.auction_due(eng))
        sid_step, bid_step = bot.decide_auction(eng)
        self.assertEqual((sid_step, bid_step), (0, None))

        # Gap between step (820) and last (240): 300ms is silent
        eng.now_ms = r_mega.ends_at_ms - 300
        self.assertFalse(bot.auction_due(eng))
        self.assertIsNone(bot.decide_auction(eng)[1])

        # Last window (<= 240ms): fires full rival-capped elite cap (78_100)
        eng.now_ms = r_mega.ends_at_ms - 240
        self.assertTrue(bot.auction_due(eng))
        _, bid_last = bot.decide_auction(eng)
        self.assertEqual(bid_last, 78_100)

    def test_slot1_cheap_backup_slot2_upgrade_and_micro_bargain_stealer(self):
        # 20-team 40-store real-field-like scarcity: Slot 1 takes cheap <=8k 1z backup,
        # Slot 2 upgrades to >=good_v anchor; or after good Slot 1 with 0 budget, steals <=800 micro-bargain
        zones = [Zone(z, f"Z{z}", 500, []) for z in range(10)]
        stores = []
        for s in range(6):  # 6 good 2z stores (v=400)
            zids = [s % 10, (s + 1) % 10]
            stores.append(Store(s, f"Good2z_{s}", 450, zids))
            for z in zids:
                zones[z].store_ids.append(s)
        for s in range(6, 26):  # 20 1z stores (v ~ 166..250 >= 0.38*400=152)
            z = s % 10
            stores.append(Store(s, f"OneZ_{s}", 350, [z]))
            zones[z].store_ids.append(s)
        gmap = GameMap(zones=zones, stores=stores, suppliers=[Supplier(0, "Sup", 18, 2000)])

        # Slot 1 on a decent 1z store (< good_v): stepped backup <= 8_000
        eng = Engine(gmap, list(range(20)), starting_balance=100_000, playing_ticks=500,
                     auction_order=[6] + list(range(6)) + list(range(7, 26)),
                     rules=GameRules(auction_round_duration_ms=10_000, auction_bid_cooldown_ms=500))
        bot = ApexBot(0)
        bot.configure_open_bidding(no_snipe=False, avoid_teams=())
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 1200  # "step" probes cheap backup
        _, backup_step = bot.decide_auction(eng)
        self.assertIsNone(backup_step)  # v2: no cheap backup early (first two thirds of rounds)

        # Simulator snipe mode also steps gently on cheap backup (<= 8_000), vs sealed-bid cap on good 2z
        bot_sim = ApexBot(0)
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 500
        _, sim_backup = bot_sim.decide_auction(eng)
        self.assertIsNone(sim_backup)  # v2: no early cheap backup

        # If Slot 1 won cheap backup (store 6 in zone 6), Slot 2 bids full anchor cap on non-overlapping good 2z
        eng.teams[0].owned_stores.add(6)
        eng.store_owner[6] = 0
        eng.teams[0].balance = 99_500
        eng.step_auction_round({})  # now Store 0 (zones 0,1)
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 500
        _, slot2_anchor = bot_sim.decide_auction(eng)
        self.assertGreaterEqual(slot2_anchor, 80_000)

        # If Slot 1 won a good 2z (store 0) leaving only $5,000 balance (budget=0),
        # Slot 2 still steals an uncontested non-overlapping store via <= 800 micro-bargain!
        eng2 = Engine(gmap, list(range(20)), starting_balance=100_000, playing_ticks=500,
                      auction_order=[15] + [s for s in range(26) if s != 15],
                      rules=GameRules(auction_round_duration_ms=10_000, auction_bid_cooldown_ms=500))
        eng2.teams[0].owned_stores.add(0)
        eng2.store_owner[0] = 0
        eng2.teams[0].balance = 5_000
        eng2.now_ms = eng2.open_rounds[0].ends_at_ms - 500
        _, micro_bid = bot_sim.decide_auction(eng2)
        self.assertEqual(micro_bid, 50)

    def test_adaptive_snipe_ms_for_50ms_250ms_1000ms_clocks(self):
        gmap = _make_synthetic_map()
        # 50ms clock (fine_clock) waits past 350ms and fires at <= 150ms with step-over-sniper
        eng = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=500,
                     auction_order=[0, 1, 2, 3, 4, 5],
                     rules=GameRules(auction_round_duration_ms=10_000))
        bot = ApexBot(0)
        for t_ms in (0, 50, 100):
            eng.now_ms = t_ms
            _, b = bot.decide_auction(eng)
            self.assertIsNone(b)
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 350
        self.assertIsNone(bot.decide_auction(eng)[1])
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 150
        _, fine_bid = bot.decide_auction(eng)
        self.assertEqual(fine_bid, 1500)

        # 250ms clock fires at 250ms tick (<= 350ms)
        bot250 = ApexBot(0)
        eng.now_ms = 0
        bot250.decide_auction(eng)
        eng.now_ms = 250
        bot250.decide_auction(eng)
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 500
        self.assertIsNone(bot250.decide_auction(eng)[1])
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 250
        self.assertIsNotNone(bot250.decide_auction(eng)[1])

        # Custom snipe_ms < 350 is respected
        bot_custom = ApexBot(0, snipe_ms=200)
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 250
        self.assertIsNone(bot_custom.decide_auction(eng)[1])
        # fine-clock (est step 70ms) caps snipe window at max(150, 2.5*70)=175ms, so probe at 150ms
        eng.now_ms = eng.open_rounds[0].ends_at_ms - 150
        self.assertIsNotNone(bot_custom.decide_auction(eng)[1])

    def test_cash_safety_keeps_working_capital_and_unknown_rival_uses_balance(self):
        gmap = _make_synthetic_map()
        for bal in (20_000, 60_000, 100_000):
            eng = Engine(gmap, [0, 1], starting_balance=100_000, playing_ticks=500,
                         auction_order=[0, 1, 2, 3, 4, 5],
                         rules=GameRules(auction_round_duration_ms=10_000))
            eng.teams[0].balance = bal
            bot = ApexBot(0)
            bot.rival_names = {1: "Never Seen Team"}  # not in team_profiles.json
            eng.teams[1].balance = 77_000
            self.assertEqual(bot._rival_threat(eng), 77_000)
            for _ in range(5):
                eng.now_ms = eng.open_rounds[0].ends_at_ms - 100
                _, b = bot.decide_auction(eng)
                if b is not None:
                    self.assertGreaterEqual(bal - b, 5_000)
                eng.step_auction_round({})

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

    def test_live_selective_step_over_sniper_and_rival_threat_top3(self):
        # 8-store map: stores 0,1,2 are top3 (pop 600 each in 2 zones -> val 600);
        # store 3 is #4 (good 2z, val 420); stores 4..7 are smaller 1z stores.
        zones = [Zone(z, f"Z{z}", 600 if z < 6 else 420, []) for z in range(10)]
        stores = [
            Store(0, "Top0", 500, [0, 1]),
            Store(1, "Top1", 500, [2, 3]),
            Store(2, "Top2", 500, [4, 5]),
            Store(3, "Anchor4", 450, [6, 7]),
            Store(4, "OneZ4", 300, [8]),
            Store(5, "OneZ5", 300, [9]),
            Store(6, "OneZ6", 300, [0]),
            Store(7, "OneZ7", 300, [2]),
        ]
        for s in stores:
            for z in s.zone_ids:
                zones[z].store_ids.append(s.id)
        gmap = GameMap(zones=zones, stores=stores, suppliers=[Supplier(0, "Sup", 18, 2000)])

        # 1) Live mode on #4 store (not top3): probes in "step", steps over sniper in "last" (<= 240ms)
        eng = Engine(
            gmap, [0, 1, 2, 3], starting_balance=100_000, playing_ticks=500,
            auction_order=[3, 0, 1, 2, 4, 5, 6, 7],
            rules=GameRules(auction_round_duration_ms=10_000, auction_bid_cooldown_ms=500),
        )
        bot = ApexBot(0)
        bot.configure_open_bidding(no_snipe=False, avoid_teams=())
        bot.rival_names = {0: "Apex", 1: "Byte M3 Pro", 2: "Sniper", 3: "Erikobot-1"}
        eng.teams[3].disqualified = True  # disqualified rival must be ignored in _rival_threat

        r4 = eng.open_rounds[0]
        self.assertEqual(r4.store_id, 3)
        self.assertIsNone(ApexBot._live_stage(eng, r4))
        eng.now_ms = r4.ends_at_ms - 1350
        self.assertIsNone(ApexBot._live_stage(eng, r4))
        eng.now_ms = r4.ends_at_ms - 1000
        self.assertEqual(ApexBot._live_stage(eng, r4), "step")
        _, step_bid = bot.decide_auction(eng)
        self.assertEqual(step_bid, 1)  # probes gently at min_bid when current_bid == 0

        eng.submit_bid(1, r4.id, 10_000)
        eng.now_ms = r4.ends_at_ms - 240
        self.assertEqual(ApexBot._live_stage(eng, r4), "last")
        _, last_4_bid = bot.decide_auction(eng)
        # Step-over-sniper on #4+: max(10001, 10000+2500, int(10000*1.08)+300) = 12_500 (not full cap!)
        # v2: store 3 is a top-5 2z store -> last-stage bid = max(1.3x, +5000, rival_threat+1), capped
        self.assertEqual(last_4_bid, 57_155)

        # 2) Live mode on top3 anchor: silent in "step", bids _rival_threat + 1 in "last"
        eng.step_auction_round({})  # advances to store 0 (top3, rem_total=7 > 2)
        r_top = eng.open_rounds[0]
        self.assertEqual(r_top.store_id, 0)
        eng.now_ms = r_top.ends_at_ms - 1000
        self.assertIsNone(bot.decide_auction(eng)[1])

        eng.submit_bid(1, r_top.id, 30_000)  # Byte M3 Pro left with 70k balance, capped by profile 55490*1.03 = 57154
        eng.now_ms = r_top.ends_at_ms - 200
        _, top_last_bid = bot.decide_auction(eng)
        # Sniper (team 2) is ignored, Erikobot-1 (team 3) is disqualified -> threat = 57_154 -> bid = 57_155
        self.assertEqual(top_last_bid, 57_155)

        # 3) Simulator fine_clock (50ms step): waits until <= 150ms and uses step-over-sniper
        eng_fine = Engine(
            gmap, [0, 1, 2, 3], starting_balance=100_000, playing_ticks=500,
            auction_order=[0, 1, 2, 3, 4, 5, 6, 7],
            rules=GameRules(auction_round_duration_ms=10_000),
        )
        bot_fine = ApexBot(0)
        for t_ms in (0, 50, 100):
            eng_fine.now_ms = t_ms
            self.assertIsNone(bot_fine.decide_auction(eng_fine)[1])
        r_f = eng_fine.open_rounds[0]
        eng_fine.submit_bid(1, r_f.id, 10_000)
        eng_fine.now_ms = r_f.ends_at_ms - 200
        self.assertIsNone(bot_fine.decide_auction(eng_fine)[1])
        eng_fine.now_ms = r_f.ends_at_ms - 150
        _, fine_step_bid = bot_fine.decide_auction(eng_fine)
        self.assertEqual(fine_step_bid, 11_500)


class StockMultTests(unittest.TestCase):
    def test_stockouts_raise_and_surplus_lowers_multiplier(self):
        from types import SimpleNamespace
        bot = ApexBot(1)
        eng = SimpleNamespace(store_stock={0: 0})
        bot._prev_avail[0] = 50
        bot._last_demand[0] = 40
        for _ in range(10):
            bot._update_stock_mult(eng, 0)
        hi = bot._stock_mult[0]
        self.assertGreater(hi, 1.0)
        self.assertLessEqual(hi, bot.cfg["stock_mult_max"] + 1e-9)
        eng.store_stock[0] = 200
        for _ in range(10):
            bot._update_stock_mult(eng, 0)
        self.assertLess(bot._stock_mult[0], hi)
        self.assertGreaterEqual(bot._stock_mult[0], 1.0)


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
