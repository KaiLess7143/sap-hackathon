import math
import unittest

from bot.training.live import LiveEngine, PROVISIONAL_ID
from bot.training.simulator.strong_bot import StrongBot

# Server-shaped JSON with sparse ids, as GET /game/state etc. return them.
STATE = {"phase": "LOBBY", "tick": 0,
         "auctionSettings": {"startingBalance": 100000, "roundDurationSeconds": 3, "pollIntervalMs": 250,
                             "bidCooldownMs": 500, "maxStoresPerTeam": 2, "minBid": 1, "maxBid": 1000000},
         "teamDisplayNames": {"Team Beta": "Team Beta", "Team Alpha": "Team Alpha"},
         "stores": [{"id": 11, "name": "North", "rating": 3.0, "owner": None, "pricing": None},
                    {"id": 12, "name": "South", "rating": 3.0, "owner": None, "pricing": None}],
         "zones": [{"id": 5, "name": "Z1", "population": 300, "storeIds": [11, 12]},
                   {"id": 6, "name": "Z2", "population": 200, "storeIds": [11]}]}
SUPPLIERS = [{"id": 7, "name": "S", "productCategory": "PRODUCE", "qualityTier": "STANDARD",
              "pricePerUnit": 20, "capacityPerTick": 500, "usedCapacity": 120}]


class FakeClient:
    def __init__(self):
        self.state, self.sent, self.balance = dict(STATE), [], 0

    def get(self, path):
        if path == "/game/state":
            return self.state
        if path == "/suppliers":
            return SUPPLIERS
        if path == "/teams/me":
            return {"teamName": "Team Beta", "balance": self.balance}
        sid = int(path.rsplit("/", 1)[1])
        return {"id": sid, "shelfCapacity": 300}

    def request(self, method, path, body=None):
        self.sent.append((method, path, body))
        return 200, None


class LiveEngineTests(unittest.TestCase):
    def setUp(self):
        self.client = FakeClient()
        self.engine = LiveEngine(self.client, playing_ticks=20, max_contract_fraction=0.25, log=lambda _: None)

    def test_ids_and_auction_mirror(self):
        e = self.engine
        self.assertEqual(e.team_index, {"Team Beta": 0, "Team Alpha": 1})
        self.assertEqual([s.source_id for s in e.map.stores], [11, 12])
        e.on_auction({"roundId": 9, "storeName": "North", "currentHighBid": 700, "currentLeader": "Team Alpha",
                      "endsAtEpochMs": 2 ** 50, "status": "OPEN"})
        self.assertEqual(e.phase, "AUCTION")
        r = e.round_for_store(0)
        self.assertEqual((r.id, r.high_bid.team_id, r.high_bid.amount), (9, 1, 700))
        # StrongBot wants 2-zone North and must outbid the visible 700 through the server.
        e.teams[0].balance = 100000
        sid, amount = StrongBot(0).decide_auction(e)
        self.assertEqual((sid, amount), (0, 1000))
        e.submit_bid(0, r.id, amount)
        self.assertEqual(self.client.sent[-1], ("POST", "/auction/bid", {"roundId": 9, "amount": 1000}))
        closed = e.on_auction({"roundId": 9, "storeName": "North", "currentHighBid": 1000,
                               "currentLeader": "Team Beta", "endsAtEpochMs": 2 ** 50, "status": "CLOSED"})
        self.assertTrue(closed)
        self.assertEqual(e.open_rounds, [])

    def test_lobby_leaderboard_keeps_balances_and_closed_rounds_charge_rivals(self):
        # Game 1: the lobby board says balance 0 for all; champion read richest rival = 0 and bid 1 all game.
        from bot.training.simulator.rival_styles import STYLES
        e = self.engine
        e.on_tick({"tick": 0, "phase": "LOBBY", "leaderboard": [
            {"teamName": "Team Alpha", "score": 0, "balance": 0, "totalRevenue": 0},
            {"teamName": "Team Beta", "score": 0, "balance": 0, "totalRevenue": 0}]})
        self.assertEqual((e.teams[0].balance, e.teams[1].balance), (100000, 100000))
        ev = {"roundId": 9, "storeName": "North", "currentHighBid": 700, "currentLeader": "Team Alpha",
              "endsAtEpochMs": e.now_ms + 500, "status": "OPEN"}
        e.on_auction(ev)
        e.teams[0].balance = 100000
        sid, amount = STYLES["champion"](0).decide_auction(e)
        self.assertGreater(amount or 0, 1)
        e.on_auction({**ev, "status": "CLOSED"})
        self.assertEqual(e.teams[1].balance, 99300)

    def test_rule_bot_runs_on_a_40_store_map(self):
        # Game 1: 40 stores / 14 zones tripped the tensor caps and the rule bot was replaced by a fallback.
        import random
        from bot.training import interface
        from bot.training.live_v6 import build_bot
        from bot.training.simulator.engine import Engine
        from bot.training.simulator.map_loader import load_runtime_map
        from bot.training.simulator.rules import GameRules
        state = {"stores": [{"id": i + 1, "name": f"S{i}"} for i in range(40)],
                 "zones": [{"id": z + 1, "name": f"Z{z}", "population": 400 + z,
                            "storeIds": [(3 * z + k) % 40 + 1 for k in range(4)]} for z in range(14)]}
        gm = load_runtime_map({"state": state, "stores": [{"id": i + 1, "shelfCapacity": 400} for i in range(40)],
                               "suppliers": [{"id": 1, "name": "S", "pricePerUnit": 20, "capacityPerTick": 500}]})
        e = Engine(gm, list(range(20)), starting_balance=100000, playing_ticks=500, rng=random.Random(1),
                   rules=GameRules(auction_round_duration_ms=10000))
        bot = build_bot("rule:champion", 0, log=lambda m: None)
        bot.prepare(e)
        self.assertIsNone(bot.fallback_reason)
        self.assertIs(bot.active, bot.primary)
        self.assertEqual(bot.primary.cfg["buffer"], 1.15)  # live supply sizing
        from bot.training.simulator.rival_styles import STYLES
        self.assertEqual(STYLES["champion"](0).cfg["buffer"], 1.03)  # simulator default unchanged
        with self.assertRaises(interface.InterfaceCapacityError):
            interface.check_caps(e)

    def test_playing_sync_and_actions_use_server_ids(self):
        e, c = self.engine, self.client
        c.state = {**STATE, "phase": "PLAYING", "tick": 1,
                   "stores": [{**STATE["stores"][0], "owner": "Team Beta",
                               "pricing": [{"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": 45}]},
                              {**STATE["stores"][1], "owner": "Team Alpha"}]}
        c.balance = 90000
        e.sync_state()
        e.sync_suppliers()
        e.on_tick({"tick": 1, "phase": "PLAYING", "leaderboard": [
            {"teamName": "Team Alpha", "score": 95000, "balance": 94000, "totalRevenue": 10, "classificationStatus": None},
            {"teamName": "Team Beta", "score": 91000, "balance": 90000, "totalRevenue": 0, "classificationStatus": None}]})
        e.on_market({"stores": [{"storeId": 11, "rating": 3.1,
                                 "inventory": [{"productCategory": "PRODUCE", "qualityTier": "STANDARD", "quantity": 40}]}]})
        self.assertEqual((e.teams[0].owned_stores, e.teams[1].owned_stores), ({0}, {1}))
        self.assertEqual((e.store_price[0], e.store_stock[0], e.store_rating[0]), (45, 40, 3.1))
        self.assertEqual(e.supplier_used_capacity, [120])
        self.assertEqual(e.net_worth(1), 95000)

        e.set_price(0, 0, 45)  # unchanged price: no request
        self.assertEqual(c.sent, [])
        cid = e.sign_contract(0, 0, 0, 100, 20, 5)
        self.assertGreaterEqual(cid, PROVISIONAL_ID)
        self.assertEqual(c.sent[-1], ("POST", "/contracts", {"supplierId": 7, "storeId": 11, "quantityPerTick": 100,
                                                             "offeredPrice": 20, "durationTicks": 5}))
        self.assertIsNone(e.cancel_contract(0, cid))  # provisional ids are never sent

        e.on_contracts({"contracts": [{"contractId": 3, "supplierId": 7, "storeId": 11, "quantityPerTick": 100,
                                       "offeredPrice": 20, "durationTicks": 5, "startTick": 2, "endTick": 6,
                                       "status": "ACTIVE"}]})
        contract = e.teams[0].contracts[3]
        self.assertEqual((contract.store_id, contract.supplier_id, contract.submitted_tick), (0, 0, 1))
        e.cancel_contract(0, 3)
        self.assertEqual(c.sent[-1], ("DELETE", "/contracts/3", None))


    def test_v6_observation_matches_simulator(self):
        import copy
        import random
        from bot.training.interface import encode
        from bot.training.simulator.engine import Engine
        e, c = self.engine, self.client
        c.state = {**STATE, "phase": "PLAYING", "tick": 1,
                   "stores": [{**STATE["stores"][0], "owner": "Team Beta",
                               "pricing": [{"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": 45}]},
                              {**STATE["stores"][1], "owner": "Team Alpha"}]}
        c.balance = 90000
        e.sync_state()
        e.sync_suppliers()
        live = encode(e, 0)
        self.assertEqual(sum(live.token_mask), 1 + 1 + 2 + 1 + 2 + 1)
        # A plain simulator engine holding the same state must encode identically.
        sim = Engine(e.map, [0, 1], starting_balance=e.starting_balance, playing_ticks=e.playing_ticks,
                     rng=random.Random(0), rules=e.rules)
        for name in ("phase", "tick", "store_owner", "store_rating", "store_price", "store_stock",
                     "supplier_used_capacity", "teams", "public_memory", "auction_rounds", "now_ms",
                     "_auction_index", "_auction_order", "_last_bid_attempt"):
            setattr(sim, name, copy.deepcopy(getattr(e, name)))
        mirrored = encode(sim, 0)
        self.assertEqual(live.flat, mirrored.flat)
        self.assertEqual(live.tokens, mirrored.tokens)

    def test_zone_stats_updates_all_store_ratings(self):
        e = self.engine
        e.on_zone_stats({"zones": [
            {"zoneId": 5, "zoneName": "Z1", "population": 300, "stores": [
                {"storeId": 11, "storeName": "North", "rating": 3.45, "ownerTeam": "Team Beta"},
                {"storeId": 12, "storeName": "South", "rating": 2.15, "ownerTeam": "Team Alpha"},
            ]},
            {"zoneId": 6, "zoneName": "Z2", "population": 200, "stores": [
                {"storeId": 11, "storeName": "North", "rating": 3.45, "ownerTeam": "Team Beta"},
            ]},
        ]})
        self.assertEqual(e.store_rating[0], 3.45)
        self.assertEqual(e.store_rating[1], 2.15)
        # Fallback by storeName when storeId is omitted, and ignores None payload cleanly.
        e.on_zone_stats({"zones": [{"stores": [{"storeName": "South", "rating": 1.8}]}]})
        self.assertEqual(e.store_rating[1], 1.8)
        e.on_zone_stats(None)

    def test_on_auction_ignores_stale_lower_bids_and_records_winner_before_close(self):
        e = self.engine
        ev_open = {"roundId": 9, "storeName": "North", "currentHighBid": 700, "currentLeader": "Team Alpha",
                   "endsAtEpochMs": 2 ** 50, "status": "OPEN"}
        e.on_auction(ev_open)
        e.submit_bid(0, 9, 1000)
        # Lagging SSE poll with stale lower bid (700) must not overwrite our higher bid (1000).
        e.on_auction(ev_open)
        r = e.auction_rounds[9]
        self.assertEqual((r.high_bid.team_id, r.high_bid.amount), (0, 1000))
        # Closing event with a higher winning bid must populate public_memory and winner before CLOSED.
        closed = e.on_auction({"roundId": 9, "storeName": "North", "currentHighBid": 1200,
                               "currentLeader": "Team Alpha", "endsAtEpochMs": 2 ** 50,
                               "status": "CLOSED", "winOutcome": "HIGH_BIDDER"})
        self.assertTrue(closed)
        self.assertEqual(r.status, "CLOSED")
        self.assertEqual(r.winner, (1, 1200))
        self.assertEqual(r.win_outcome, "HIGH_BIDDER")
        self.assertIn(1200, e.public_memory.bids[1])
        self.assertEqual(e.teams[1].balance, 98800)
        # Uncontested NO_BIDS round leaves winner=None.
        e.on_auction({"roundId": 10, "storeName": "South", "currentHighBid": 0,
                      "currentLeader": None, "endsAtEpochMs": 2 ** 50,
                      "status": "CLOSED", "winOutcome": "NO_BIDS"})
        self.assertIsNone(e.auction_rounds[10].winner)
        self.assertEqual(e.auction_rounds[10].win_outcome, "NO_BIDS")

    def test_on_tick_updates_balances_during_auction(self):
        e = self.engine
        e.on_tick({"tick": 0, "phase": "LOBBY", "leaderboard": [
            {"teamName": "Team Beta", "score": 0, "balance": 0, "totalRevenue": 0},
            {"teamName": "Team Alpha", "score": 0, "balance": 0, "totalRevenue": 0}]})
        self.assertEqual((e.teams[0].balance, e.teams[1].balance), (100000, 100000))
        e.on_tick({"tick": 0, "phase": "AUCTION", "leaderboard": [
            {"teamName": "Team Beta", "score": 100000, "balance": 100000, "totalRevenue": 0},
            {"teamName": "Team Alpha", "score": 100000, "balance": 65000, "totalRevenue": 0}]})
        self.assertEqual((e.teams[0].balance, e.teams[1].balance), (100000, 65000))

    def test_ensure_shield_prices_and_ignores_400(self):
        e, c = self.engine, self.client
        c.state = {**STATE, "phase": "AUCTION", "tick": 0,
                   "stores": [{**STATE["stores"][0], "owner": "Team Beta", "pricing": []},
                              {**STATE["stores"][1], "owner": "Team Alpha"}]}
        c.balance = 95000
        e.sync_state()

        orig_request = c.request
        c.request = lambda m, p, b=None: (400, {"error": "wrong phase"})
        e.ensure_shield_prices()
        self.assertEqual(e.store_price[0], 0)  # 400 safely ignored

        c.request = orig_request
        e.ensure_shield_prices()
        shield = int(math.ceil(e._reservation_price))
        self.assertEqual(e.store_price[0], shield)
        self.assertEqual(c.sent[-1], ("PUT", "/stores/11/pricing",
                                      {"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": shield}))
        # Idempotent once priced.
        sent_before = len(c.sent)
        e.ensure_shield_prices()
        self.assertEqual(len(c.sent), sent_before)

    def test_live_v6_respects_custom_bot_methods(self):
        from bot.training.live_v6 import LiveV6Bot
        from bot.training.simulator.rival_styles import STYLES

        class CustomApex:
            def __init__(self, team_id):
                self.team_id = team_id
                self.cfg = {"buffer": 1.0, "custom": True}
                self.prepared_with = None
                self.open_calls = []
                self.avoid_calls = []

            def prepare(self, engine):
                self.prepared_with = engine

            def set_open_bidding(self, no_snipe=False):
                self.open_calls.append(no_snipe)

            def set_avoid_teams(self, avoid):
                self.avoid_calls.append(set(avoid))

            def decide_auction(self, engine):
                return 0, None

            def act_playing(self, engine):
                pass

        apex = CustomApex(0)
        champ = STYLES["champion"](0)
        v6 = LiveV6Bot(0, apex, champ, log=lambda _: None)
        v6.prepare(self.engine)
        self.assertIs(apex.prepared_with, self.engine)
        self.assertEqual(apex.cfg, {"buffer": 1.0, "custom": True})  # non-CatalogBot cfg untouched
        self.assertEqual(champ.cfg["buffer"], 1.15)  # CatalogBot fallback still gets buffer

        v6.set_open_bidding(True, {1})
        self.assertEqual(apex.open_calls, [True])
        self.assertEqual(apex.avoid_calls, [{1}])
        self.assertNotIn("timing", apex.cfg)  # custom cfg not mutated directly
        self.assertEqual(champ.cfg["timing"], "open")
        self.assertEqual(champ.avoid_teams, {1})

    def test_60_store_map_and_unknown_ids_guard_against_keyerror(self):
        from bot.training.live_v6 import build_bot

        stores_60 = [{"id": i + 1, "name": f"Store{i + 1}", "rating": 3.0, "owner": None, "pricing": None}
                     for i in range(60)]
        zones_20 = [{"id": z + 1, "name": f"Z{z + 1}", "population": 400 + z,
                     "storeIds": [(3 * z + k) % 60 + 1 for k in range(4)]} for z in range(20)]
        suppliers_10 = [{"id": k + 1, "name": f"Sup{k + 1}", "productCategory": "PRODUCE",
                         "qualityTier": "STANDARD", "pricePerUnit": 18 + (k % 5),
                         "capacityPerTick": 500, "usedCapacity": 50} for k in range(10)]
        state_60 = {**STATE, "stores": stores_60, "zones": zones_20}

        class Client60:
            def __init__(self):
                self.state, self.suppliers, self.sent = state_60, suppliers_10, []

            def get(self, path):
                if path == "/game/state":
                    return self.state
                if path == "/suppliers":
                    return self.suppliers
                if path == "/teams/me":
                    return {"teamName": "Team Beta", "balance": 100000}
                return {"id": int(path.rsplit("/", 1)[1]), "shelfCapacity": 400}

            def request(self, method, path, body=None):
                self.sent.append((method, path, body))
                return 200, None

        c60 = Client60()
        e60 = LiveEngine(c60, playing_ticks=100, max_contract_fraction=0.25, log=lambda _: None)
        self.assertEqual(len(e60.map.stores), 60)
        self.assertEqual(len(e60.map.suppliers), 10)
        bot = build_bot("rule:apex", e60.team_id, log=lambda _: None)
        bot.prepare(e60)
        self.assertIsNone(bot.fallback_reason)
        self.assertIs(bot.active, bot.primary)
        e60.on_auction({"roundId": 1, "storeName": "Store1", "currentHighBid": 100,
                        "currentLeader": "Team Alpha", "endsAtEpochMs": e60.now_ms + 500, "status": "OPEN"})
        sid, amount = bot.decide_auction(e60)
        self.assertEqual(sid, 0)
        self.assertGreater(amount or 0, 100)
        c60.state = {**state_60, "phase": "PLAYING", "tick": 1,
                     "stores": [{**s, "owner": "Team Beta" if s["id"] == 60 else None} for s in stores_60]}
        e60.sync_state()
        e60.sync_suppliers()
        bot.act_playing(e60)

        # Unknown storeId/supplierId/storeName (e.g. server rotated to a larger game) must not raise KeyError.
        logs = []
        c = FakeClient()
        e = LiveEngine(c, playing_ticks=20, max_contract_fraction=0.25, log=logs.append)
        c.state = {**STATE, "phase": "PLAYING", "tick": 1,
                   "stores": [{**STATE["stores"][0], "owner": "Team Beta"},
                              {"id": 41, "name": "Store41", "rating": 3.0, "owner": "Team Alpha", "pricing": None}]}
        c.suppliers = SUPPLIERS + [{"id": 8, "usedCapacity": 99}]
        orig_get = c.get
        c.get = lambda path: c.suppliers if path == "/suppliers" else orig_get(path)

        e.sync_state()
        self.assertEqual(e.teams[0].owned_stores, {0})
        self.assertTrue(any("41" in msg for msg in logs))
        e.sync_suppliers()
        self.assertEqual(e.supplier_used_capacity, [120])
        self.assertFalse(e.on_auction({"roundId": 99, "storeId": 41, "storeName": "North",
                                       "endsAtEpochMs": 2 ** 50, "status": "OPEN"}))
        self.assertFalse(e.on_auction({"roundId": 100, "storeName": "Store41",
                                       "endsAtEpochMs": 2 ** 50, "status": "OPEN"}))
        e.on_zone_stats({"zones": [{"stores": [
            {"storeId": 41, "storeName": "North", "rating": 1.1},
            {"storeId": 12, "storeName": "South", "rating": 2.75}]}]})
        self.assertEqual(e.store_rating[1], 2.75)
        e.on_market({"stores": [{"storeId": 41, "rating": 1.0, "inventory": []},
                                {"storeId": 11, "rating": 3.2,
                                 "inventory": [{"productCategory": "PRODUCE", "quantity": 55}]}]})
        self.assertEqual((e.store_rating[0], e.store_stock[0]), (3.2, 55))
        e.on_contracts({"contracts": [
            {"contractId": 1, "supplierId": 8, "storeId": 11, "quantityPerTick": 10, "offeredPrice": 20,
             "durationTicks": 5, "startTick": 2, "endTick": 6, "status": "ACTIVE"},
            {"contractId": 2, "supplierId": 7, "storeId": 41, "quantityPerTick": 10, "offeredPrice": 20,
             "durationTicks": 5, "startTick": 2, "endTick": 6, "status": "ACTIVE"},
            {"contractId": 3, "supplierId": 7, "storeId": 11, "quantityPerTick": 10, "offeredPrice": 20,
             "durationTicks": 5, "startTick": 2, "endTick": 6, "status": "ACTIVE"}]})
        self.assertEqual(list(e.teams[0].contracts.keys()), [3])


if __name__ == "__main__":
    unittest.main()
