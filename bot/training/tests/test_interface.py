import random
import unittest

from bot.training.interface import (BID_MIN, BID_PASS, CONTRACT_CANCEL, CONTRACT_SIGN, FLAT_DIM, N_PRICE, SHIELD, TOKEN_COUNT, TOKEN_DIM,
                                    InterfaceBot, InterfaceCapacityError, RivalMemory, apply_auction,
                                    apply_playing, auction_action_from_bid, bid_amounts, bid_mask, encode, price_for)
from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules

ROSTER = ["strong", "adaptive", "multi_supplier", "high_bidder", "price_cutter", "supplier_hoarder",
          "dynamic_economist", "zone_portfolio", "conservative_investor", "fast_adaptive"] * 2


def new_engine(seed=0, teams=20):
    return Engine(load_map(), list(range(teams)), starting_balance=100000, playing_ticks=50,
                  rng=random.Random(seed), rules=GameRules(auction_round_duration_ms=10000))


def play(seed, wrap_seat=None):
    rng = random.Random(seed)
    e = Engine(load_map(), list(range(20)), starting_balance=100000, playing_ticks=50, rng=rng,
               rules=GameRules(auction_round_duration_ms=10000))
    bots = [STYLES[ROSTER[i]](i) for i in range(20)]
    if wrap_seat is not None:
        bots[wrap_seat] = InterfaceBot(bots[wrap_seat])
    while e.phase == AUCTION:
        requests = []
        for b in bots:
            sid, amount = b.decide_auction(e)
            r = e.round_for_store(sid)
            if r and amount is not None:
                requests.append((b.team_id, r.id, amount))
        rng.shuffle(requests)
        for team_id, rid, amount in requests:
            e.submit_bid(team_id, rid, amount)
        e.advance_auction(1000)
    while e.phase == PLAYING:
        for b in bots:
            b.act_playing(e)
        e.step_tick()
    return e, bots


def to_playing(e, team_id=0, store_id=0):
    """Gives `team_id` store `store_id` and skips the auction."""
    e.teams[team_id].owned_stores.add(store_id)
    e.store_owner[store_id] = team_id
    e.phase = PLAYING


class ObservationTests(unittest.TestCase):
    def test_shapes_and_padding(self):
        e = new_engine()
        o = encode(e, 0)
        self.assertEqual(len(o.flat), FLAT_DIM)
        self.assertEqual((len(o.tokens), len(o.tokens[0])), (TOKEN_COUNT, TOKEN_DIM))
        # default map: 1 global + 1 self + 24 stores + 7 suppliers + 8 zones + 19 rivals are real
        self.assertEqual(sum(o.token_mask), 1 + 1 + 24 + 7 + 8 + 19)

    def test_too_many_teams(self):
        with self.assertRaises(InterfaceCapacityError):
            encode(new_engine(teams=33), 0)

    def test_rival_private_state_is_hidden(self):
        e = new_engine()
        to_playing(e, 0, 0)
        e.teams[1].owned_stores.add(1)
        e.store_owner[1] = 1
        before = encode(e, 0)
        e.store_price[1], e.store_stock[1] = 30, 120
        e.sign_contract(1, 1, 0, 50, e.map.suppliers[0].price_per_unit, 3)
        after = encode(e, 0)
        # Only the rival's public balance (leaderboard) may change: compare everything else.
        cash_only = [i for i, (a, b) in enumerate(zip(before.flat, after.flat)) if a != b]
        self.assertTrue(all(i >= FLAT_DIM - 31 * 7 for i in cash_only), cash_only)

    def test_rival_memory_round_trip(self):
        e, _ = play(0)
        names = {t: f"Team {t}" for t in range(20)}
        memory = RivalMemory()
        memory.record_game(e, names)
        self.assertEqual(memory.stats["Team 1"]["games"], 1)
        self.assertEqual(memory.features("Team 1", 100000)[-1], 0.0)
        self.assertEqual(memory.features("Unknown", 100000)[-1], 1.0)


class ActionTests(unittest.TestCase):
    def test_minimum_raise(self):
        e = new_engine()
        r = e.open_rounds[0]
        self.assertTrue(e.submit_bid(1, r.id, 700))
        e.advance_auction(600)  # past team 0's cooldown window
        self.assertEqual(bid_amounts(e, 0, r.store_id)[BID_MIN], 701)
        apply_auction(e, 0, r.store_id, BID_MIN)
        self.assertEqual((r.high_bid.team_id, r.high_bid.amount), (0, 701))

    def test_teacher_bid_maps_to_grid_point_not_below(self):
        e = new_engine()
        r = e.open_rounds[0]
        e.submit_bid(1, r.id, 3000)
        e.advance_auction(600)
        amounts = bid_amounts(e, 0, r.store_id)
        for want in (3001, 3330, 5000, 12345, 80000):
            action, err = auction_action_from_bid(e, 0, r.store_id, want)
            got = amounts[action["bid"]]
            self.assertGreaterEqual(got, want)
            self.assertLess(got, want * 2.0)
        action, _ = auction_action_from_bid(e, 0, r.store_id, 10 ** 6)  # above every grid point: the highest legal one
        self.assertEqual(amounts[action["bid"]], max(a for a in amounts if a is not None))

    def test_masks_when_store_cap_reached(self):
        e = new_engine()
        e.teams[0].owned_stores.update({20, 21})
        r = e.open_rounds[0]
        self.assertEqual(bid_mask(e, 0, r.store_id), [True] + [False] * 11)
        self.assertIsNone(apply_auction(e, 0, r.store_id, BID_MIN))

    def test_masks_when_cash_below_minimum(self):
        e = new_engine()
        r = e.open_rounds[0]
        e.submit_bid(1, r.id, 5000)
        e.teams[0].balance = 4000
        self.assertFalse(any(bid_mask(e, 0, r.store_id)[1:]))
        self.assertIsNone(apply_auction(e, 0, r.store_id, BID_PASS))

    def test_whole_unit_markup(self):
        e = new_engine()
        to_playing(e)
        k = 0
        list_price = e.map.suppliers[k].price_per_unit
        apply_playing(e, 0, 0, {"price": 5, "contract": CONTRACT_SIGN, "supplier": k, "markup": 3,
                                "quantity": 3, "duration": 1})
        contract = next(iter(e.teams[0].contracts.values()))
        self.assertEqual(contract.offered_price, list_price + 3)
        self.assertEqual(e.store_price[0], price_for(e, 5))


class ShieldAndCancelTests(unittest.TestCase):
    def test_shield_price(self):
        import math
        e = new_engine()
        to_playing(e)
        self.assertEqual((N_PRICE, SHIELD), (33, 32))
        shield = math.ceil(e._reservation_price)
        self.assertEqual(price_for(e, SHIELD), shield)
        self.assertGreater(price_for(e, SHIELD), price_for(e, 0))
        apply_playing(e, 0, 0, {"price": SHIELD, "contract": 0, "supplier": 0, "markup": 0,
                                "quantity": 0, "duration": 0})
        self.assertEqual(e.store_price[0], shield)

    def test_recorder_maps_high_price_to_shield(self):
        from bot.training.interface import capture_playing

        class Bot:
            team_id = 0
            def act_playing(self, engine):
                engine.set_price(0, 0, 10 ** 4)

        e = new_engine()
        to_playing(e)
        actions, err = capture_playing(e, 0, Bot())
        self.assertEqual(actions[0]["price"], SHIELD)
        self.assertEqual(err, 0.0)

    def test_cancel_targets_contract_closest_to_end(self):
        e = new_engine()
        to_playing(e)
        p = e.map.suppliers[0].price_per_unit
        late = e.sign_contract(0, 0, 0, 5, p, 5)   # submitted first, ends last
        early = e.sign_contract(0, 0, 1, 5, e.map.suppliers[1].price_per_unit, 3)
        self.assertTrue(late and early)
        apply_playing(e, 0, 0, {"price": 0, "contract": CONTRACT_CANCEL, "supplier": 0, "markup": 0,
                                "quantity": 0, "duration": 0})
        self.assertEqual(e.teams[0].contracts[early].status, "CANCELLED")
        self.assertNotEqual(e.teams[0].contracts[late].status, "CANCELLED")


class RecorderTests(unittest.TestCase):
    def test_wrapped_rule_bots_are_not_worse(self):
        # The interface rounds quantities down to fit free supplier capacity, which
        # fixes rule bots' stuck QUEUED contracts; so the wrapped bot may do better.
        for seat in (0, 1, 2):
            base = sum(play(seed)[0].net_worth(seat) for seed in range(5))
            wrapped, errors = 0, []
            for seed in range(5):
                e, bots = play(seed, seat)
                wrapped += e.net_worth(seat)
                errors += bots[seat].errors
            self.assertGreaterEqual(wrapped, 0.95 * base, ROSTER[seat])
            self.assertLess(sum(errors) / len(errors), 0.05, ROSTER[seat])


class VersionTests(unittest.TestCase):
    def test_v5_checkpoint_rejected_with_both_versions(self):
        from bot.training.checkpoint import v6_payload, validate_v6
        validate_v6(v6_payload({}, {}, 0, {}, "expert"))
        with self.assertRaisesRegex(ValueError, r"\(5, None\).*\(6, 1\)"):
            validate_v6({"observation_version": 5})


if __name__ == "__main__":
    unittest.main()
