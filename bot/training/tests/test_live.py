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


if __name__ == "__main__":
    unittest.main()
