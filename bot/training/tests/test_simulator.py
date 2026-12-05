import unittest

from bot.training.simulator.engine import Engine, Contract, PLAYING, FINISHED
from bot.training.simulator.map_loader import GameMap, Store, Supplier, Zone, load_runtime_map
from bot.training.simulator.rules import GameRules, java_round
from bot.training.simulator.auction import zone_batches


def small_map(population=200, capacity=500, supply=100):
    return GameMap([Zone(0, 'zone', population, [0, 1])],
                   [Store(0, 'a', capacity, [0]), Store(1, 'b', capacity, [0])],
                   [Supplier(0, 'supplier', 20, supply)])


def playing(rules=None, game_map=None, ticks=50):
    e = Engine(game_map or small_map(), [0, 1], playing_ticks=ticks, rules=rules, auction_order=[0, 1])
    e.step_auction_round({0: 1})
    e.step_auction_round({1: 1})
    return e


class EconomicTests(unittest.TestCase):
    def test_java_half_rounding_affects_sales(self):
        e = playing(game_map=small_map(population=3))
        e.store_stock = [10, 10]
        e.set_price(0, 0, 10)
        e.set_price(1, 1, 10)
        e.step_tick()
        # round(1.5)=2 customers, round(3 * 5/6)=3 sales, not Python's 2.
        self.assertEqual(e.store_stock, [7, 7])
        self.assertEqual(java_round(2.5), 3)

    def test_manual_rating_example(self):
        e = playing()
        e.store_stock = [80, 50]
        e.set_price(0, 0, 20)
        e.set_price(1, 1, 40)
        e.step_tick()
        self.assertEqual(e.teams[0].total_revenue, 1600)
        self.assertEqual(e.teams[1].total_revenue, 2000)
        self.assertAlmostEqual(e.store_rating[0], 3.013888888888889)
        self.assertAlmostEqual(e.store_rating[1], 2.981777777777778)

    def test_duration_one_expires_without_delivery(self):
        e = playing()
        cid = e.sign_contract(0, 0, 0, 10, 20, 1)
        self.assertEqual(e.net_worth(0), 99959)
        e.step_tick()
        self.assertEqual(e.teams[0].contracts[cid].status, 'EXPIRED')
        self.assertEqual(e.store_stock[0], 0)
        self.assertEqual(e.net_worth(0), 99799)

    def test_queue_activation_delivery_expiry_order(self):
        e = playing(game_map=small_map(supply=10))
        e.set_price(0, 0, 100)
        e.set_price(1, 1, 100)
        a = e.sign_contract(0, 0, 0, 10, 21, 3)
        b = e.sign_contract(1, 1, 0, 10, 20, 5)
        e.step_tick()
        self.assertEqual(e.store_stock, [0, 0])
        self.assertEqual(e.teams[0].contracts[a].start_tick, 1)
        e.step_tick()
        e.step_tick()  # a delivers then expires; b cannot use released capacity yet
        self.assertEqual(e.store_stock, [20, 0])
        self.assertEqual(e.teams[1].contracts[b].status, 'QUEUED')
        e.step_tick()
        self.assertEqual(e.teams[1].contracts[b].start_tick, 4)
        e.step_tick()
        self.assertEqual(e.store_stock, [20, 10])
        self.assertEqual(e.supplier_used_capacity, [0])

    def test_refund_uses_activation_and_integer_floor(self):
        c = Contract(1, 0, 0, 0, 10, 50, 5, 10, 'ACTIVE', 11, 15)
        self.assertEqual(c.cancellation_value(13), 1200)
        c = Contract(1, 0, 0, 0, 1, 23, 3, 0, end_tick=3)
        self.assertEqual(c.cancellation_value(0), 56)
        self.assertEqual(c.cancellation_value(3), 0)

    def test_overflow_is_lost_and_cancellation_score_neutral(self):
        e = playing(game_map=small_map(capacity=7))
        e.set_price(0, 0, 100)
        c = e.sign_contract(0, 0, 0, 10, 20, 5)
        e.step_tick()
        e.step_tick()
        self.assertEqual(e.store_stock[0], 7)
        before = e.net_worth(0)
        self.assertIsNotNone(e.cancel_contract(0, c))
        self.assertEqual(e.net_worth(0), before)
        self.assertEqual(e.supplier_used_capacity[0], 0)

    def test_limits_and_invalid_requests_do_not_charge(self):
        rules = GameRules(max_live_contracts_per_team=1, max_contracts_per_team=2)
        e = playing(rules)
        a = e.sign_contract(0, 0, 0, 10, 20, 5)
        before = e.teams[0].balance
        self.assertIsNone(e.sign_contract(0, 0, 0, 10, 20, 5))
        self.assertIsNone(e.sign_contract(0, -1, 0, 10, 20, 5))
        self.assertIsNone(e.sign_contract(0, 0, 0, 1.5, 20, 5))
        self.assertFalse(e.set_price(0, 0, True))
        self.assertEqual(e.teams[0].balance, before)
        e.cancel_contract(0, a)
        b = e.sign_contract(0, 0, 0, 10, 20, 5)
        e.cancel_contract(0, b)
        self.assertIsNone(e.sign_contract(0, 0, 0, 10, 20, 5))

    def test_final_live_contract_value_and_no_more_actions(self):
        e = playing(ticks=20)
        for _ in range(19):
            e.step_tick()
        cid = e.sign_contract(0, 0, 0, 10, 20, 2)
        e.step_tick()
        self.assertEqual(e.phase, FINISHED)
        self.assertEqual(e.teams[0].contracts[cid].status, 'ACTIVE')
        self.assertEqual(e.net_worth(0) - e.teams[0].balance, 320)
        self.assertIsNone(e.cancel_contract(0, cid))
        self.assertFalse(e.set_price(0, 0, 10))

    def test_runtime_map_non_contiguous_ids(self):
        m = load_runtime_map({'state': {'stores': [{'id': 42, 'name': 'b'}, {'id': 9, 'name': 'a'}],
             'zones': [{'id': 7, 'name': 'z', 'population': 10, 'storeIds': [42, 9]}]},
             'stores': [{'id': 42, 'shelfCapacity': 33}, {'id': 9, 'shelfCapacity': 17}],
             'suppliers': [{'id': 90, 'name': 's', 'pricePerUnit': 20, 'capacityPerTick': 100}]})
        self.assertEqual([s.source_id for s in m.stores], [9, 42])
        self.assertEqual(m.zones[0].store_ids, [1, 0])
        self.assertEqual(m.suppliers[0].source_id, 90)

    def test_configurable_rules(self):
        e = playing(GameRules(initial_rating=4, min_rating=2, max_rating=4,
                              stockout_penalty_scale=0.1, contract_cancel_penalty_percent=50,
                              max_contract_duration_fraction=0.5))
        self.assertEqual(e.max_duration_ticks(), 25)
        c = e.sign_contract(0, 0, 0, 1, 20, 10)
        self.assertEqual(e.teams[0].contracts[c].cancellation_value(0, 50), 100)
        e.step_tick()
        self.assertAlmostEqual(e.store_rating[0], 3.92)


class AuctionTests(unittest.TestCase):
    def test_bids_are_incremental_and_cooldown_includes_rejections(self):
        e = Engine(small_map(), [0, 1], auction_order=[0, 1])
        self.assertTrue(e.submit_bid(0, 1, 10))
        self.assertFalse(e.submit_bid(1, 1, 10))
        self.assertEqual(e.last_bid_error, 'BID_TOO_LOW')
        self.assertFalse(e.submit_bid(1, 1, 11))
        self.assertEqual(e.last_bid_error, 'BID_RATE_LIMITED')
        e.advance_auction(500)
        self.assertTrue(e.submit_bid(1, 1, 11))
        self.assertTrue(e.submit_bid(0, 1, 12))
        e.advance_auction(500)
        self.assertFalse(e.submit_bid(0, 1, 13))
        self.assertEqual(e.last_bid_error, 'ALREADY_LEADING')
        e.advance_auction(9000)
        self.assertEqual(e.store_owner[0], 0)
        self.assertEqual(e.teams[0].balance, 99988)

    def test_deadline_before_next_poll(self):
        e = Engine(small_map(), [0, 1], rules=GameRules(auction_poll_interval_ms=300), auction_order=[0, 1])
        e.advance_auction(10000)
        self.assertEqual(e.auction_rounds[1].status, 'OPEN')
        self.assertFalse(e.submit_bid(0, 1, 1))
        self.assertEqual(e.last_bid_error, 'ROUND_EXPIRED')
        e.advance_auction(200)
        self.assertEqual(e.auction_rounds[1].win_outcome, 'NO_BIDS')

    def test_parallel_fallback_cash_and_no_reservations(self):
        e = Engine(small_map(), [0, 1], starting_balance=100,
                   rules=GameRules(auction_strategy='ZONE_PARALLEL'))
        self.assertTrue(e.submit_bid(1, 2, 40))
        self.assertTrue(e.submit_bid(0, 1, 70))
        e.advance_auction(500)
        self.assertTrue(e.submit_bid(0, 2, 60))
        self.assertEqual(e.teams[0].balance, 100)
        e.advance_auction(9500)
        self.assertEqual(e.store_owner, [0, 1])
        self.assertEqual(e.auction_rounds[2].win_outcome, 'FALLBACK')
        self.assertEqual(e.auction_rounds[2].high_bid.team_id, 0)

    def test_parallel_tie_timestamp_and_store_cap(self):
        e = Engine(small_map(), [0, 1], rules=GameRules(auction_strategy='ZONE_PARALLEL', auction_max_stores_per_team=1))
        e.submit_bid(1, 1, 30)
        e.submit_bid(0, 2, 50)
        e.advance_auction(500)
        e.submit_bid(0, 1, 50)
        e.advance_auction(9500)
        self.assertEqual(e.store_owner, [1, 0])
        self.assertEqual(e.auction_rounds[1].win_outcome, 'FALLBACK')

    def test_cooldown_survives_round_change(self):
        e = Engine(small_map(), [0, 1], auction_order=[0, 1])
        e.advance_auction(9900)
        e.submit_bid(0, 1, 1)
        e.advance_auction(100)
        self.assertFalse(e.submit_bid(0, 2, 1))
        self.assertEqual(e.last_bid_error, 'BID_RATE_LIMITED')

    def test_batches_merge_singletons_and_deduplicate(self):
        m = GameMap([Zone(0, 'a', 20, [0, 1]), Zone(1, 'b', 20, [1, 2]), Zone(2, 'c', 20, [3, 4])],
            [Store(0, '0', 10, [0]), Store(1, '1', 10, [0, 1]), Store(2, '2', 10, [1]),
             Store(3, '3', 10, [2]), Store(4, '4', 10, [2])], [Supplier(0, 's', 20, 100)])
        self.assertEqual(zone_batches(m), [[0, 1], [3, 4, 2]])

    def test_classification(self):
        e = Engine(small_map(), [0, 1])
        e.teams[1].identified = False
        self.assertEqual(e.classification(0), 'DNQ')
        self.assertEqual(e.classification(1), 'DNS')
        e.teams[0].disqualified = True
        self.assertEqual(e.classification(0), 'DSQ')


if __name__ == '__main__':
    unittest.main()
