import argparse
import copy
import json
import os
import sys
import tempfile
import time
import unittest

from bot.training import play_live
from bot.training.tests.test_live import STATE, SUPPLIERS

KEY = "SECRETKEY123"
ME = "Team Beta"


def sse(event, data):
    return [f"event: {event}\n".encode(), f"data: {json.dumps(data)}\n".encode(), b"\n"]


class FakeServer(play_live.LoggingClient):
    """LoggingClient with the network replaced: a tiny scripted 1-round, 2-tick game."""
    retry_s = 0.05

    def __init__(self, base, key, logs):
        super().__init__(base, key, logs)
        self.phase, self.opens, self.sent = "LOBBY", 0, []

    def state(self):
        s = copy.deepcopy(STATE)
        s["phase"] = self.phase
        if self.phase != "LOBBY":
            s["stores"][0]["owner"] = ME
        return s

    def _send(self, method, path, body):
        self.sent.append((method, path, body))
        if method != "GET":
            return 200, {"ok": True}
        if path == "/game/state":
            return 200, self.state()
        if path == "/suppliers":
            return 200, SUPPLIERS
        if path == "/teams/me":
            return 200, {"teamName": ME, "balance": 100000, "apiKey": KEY}  # echoes the key: must be scrubbed
        if path == "/leaderboard":
            return 200, [{"teamName": ME, "score": 120000}, {"teamName": "Team Alpha", "score": 90000}]
        return 200, {"id": int(path.rsplit("/", 1)[1]), "shelfCapacity": 300}

    def _open(self):
        self.opens += 1
        return self._script() if self.opens == 1 else iter([])

    def _decisions(self):
        return os.path.getsize(os.path.join(self.logs.dir, "decisions.jsonl"))

    def _wait_decision(self, size0):  # the stream thread runs ahead of the loop: let the loop catch up
        for _ in range(100):
            if self._decisions() > size0:
                return
            time.sleep(0.05)

    def _script(self):
        auction = {"roundId": 9, "storeName": "North", "currentHighBid": None, "currentLeader": None,
                   "endsAtEpochMs": 2 ** 50, "status": "OPEN"}
        yield b": heartbeat\n"
        yield from sse("auction", auction)
        self._wait_decision(0)
        yield from (b"event: tick\n", b"data: {not json\n", b"\n")  # one raw line per item, like a socket
        self.phase = "PLAYING"
        yield from sse("auction", {**auction, "currentHighBid": 500, "currentLeader": ME, "status": "CLOSED"})
        market = {"stores": [{"storeId": 11, "rating": 3.0, "inventory": []}]}
        for tick in (1, 2):
            sz = self._decisions()
            yield from sse("tick", {"phase": "PLAYING", "tick": tick, "leaderboard": []})
            yield from sse("zone-stats", {"zones": [{"zoneId": 5, "stores": [
                {"storeId": 11, "storeName": "North", "rating": 3.0, "ownerTeam": ME},
                {"storeId": 12, "storeName": "South", "rating": 2.85, "ownerTeam": "Team Alpha"}]}]})
            yield from sse("market", market)
            yield from sse("contracts", {"contracts": []})
            self._wait_decision(sz)
        self.phase = "FINISHED"
        yield from sse("tick", {"phase": "FINISHED", "tick": 3, "leaderboard": []})


class PlayLiveTests(unittest.TestCase):
    def test_full_game_logs(self):
        d = tempfile.mkdtemp()
        args = argparse.Namespace(bot="rule:champion", server="http://fake", team=ME, key=KEY, game="g1",
                                  playing_ticks=2, max_contract_fraction=0.5, fallback=None, log_dir=d)
        rc = play_live.run(args, client_cls=FakeServer)
        self.assertEqual(rc, 0)
        texts = {}
        for n in ("http.jsonl", "events.jsonl", "decisions.jsonl", "errors.log", "summary.md"):
            with open(os.path.join(d, n), encoding="utf-8") as f:
                texts[n] = f.read()
        for name, text in texts.items():
            self.assertNotIn(KEY, text, name)
        self.assertIn("REDACTED", texts["http.jsonl"])
        http = [json.loads(x) for x in texts["http.jsonl"].splitlines()]
        self.assertTrue(all({"method", "path", "status", "ms"} <= set(r) for r in http))
        self.assertIn("/leaderboard", [r["path"] for r in http])
        # Pre-tick-1 shield price (ceil(R) = 60) must be PUT before playing decisions.
        pricing_puts = [r for r in http if r["method"] == "PUT" and r["path"] == "/stores/11/pricing"]
        self.assertTrue(any(r["body"]["price"] == 60 for r in pricing_puts), pricing_puts)
        first_play_idx = [i for i, r in enumerate(http) if r["path"] == "/suppliers"][1]  # [0] is LiveEngine.__init__
        shield_idx = next(i for i, r in enumerate(http) if r["path"] == "/stores/11/pricing" and r["body"]["price"] == 60)
        self.assertLess(shield_idx, first_play_idx)
        ev = [json.loads(x) for x in texts["events.jsonl"].splitlines()]
        kinds = {e["kind"] for e in ev}
        self.assertLessEqual({"start", "open", "event", "heartbeat", "parse_error", "closed"}, kinds)
        self.assertEqual([e["event"] for e in ev if e["kind"] == "event"].count("tick"), 3)
        self.assertEqual([e["event"] for e in ev if e["kind"] == "event"].count("zone-stats"), 2)
        dec = [json.loads(x) for x in texts["decisions.jsonl"].splitlines()]
        self.assertTrue(any(r["kind"] == "auction" for r in dec), (dec[:3], texts["errors.log"][:1500], ev[:12]))
        self.assertEqual(sum(r["kind"] == "playing" for r in dec), 2)
        self.assertTrue(all({"tick", "phase", "obs", "action", "compute_ms", "deadline_margin_ms"} <= set(r) for r in dec))
        self.assertIn("rank: 1 of 2", texts["summary.md"])
        self.assertIn("outcome: finished", texts["summary.md"])
        self.assertEqual(texts["errors.log"], "", texts["errors.log"])

    def test_no_snipe_and_avoid_teams_for_bare_and_rule_bots(self):
        from bot.training.simulator.rival_styles import STYLES

        created = []

        class CustomApex:
            def __init__(self, team_id):
                self.team_id = team_id
                self.prepared = False
                self.open_args = None
                self.avoid_args = None
                created.append(self)

            def prepare(self, engine, client=None):
                self.prepared = True

            def set_open_bidding(self, no_snipe=False):
                self.open_args = no_snipe

            def set_avoid_teams(self, avoid):
                self.avoid_args = set(avoid)

            def decide_auction(self, engine):
                return 0, None

            def act_playing(self, engine):
                pass

        STYLES["_test_apex"] = CustomApex
        try:
            for spec in ("rule:champion", "champion", "strong", "_test_apex", "rule:_test_apex"):
                d = tempfile.mkdtemp()
                args = argparse.Namespace(bot=spec, server="http://fake", team=ME, key=KEY, game="g1",
                                          playing_ticks=2, max_contract_fraction=0.5, fallback=None,
                                          no_snipe=True, avoid_teams="Team Alpha", log_dir=d)
                rc = play_live.run(args, client_cls=FakeServer)
                self.assertEqual(rc, 0, spec)
                with open(os.path.join(d, "errors.log"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), "", spec)
            self.assertEqual(len(created), 2)
            for inst in created:
                self.assertTrue(inst.prepared)
                self.assertTrue(inst.open_args)
                self.assertEqual(inst.avoid_args, {1})
        finally:
            STYLES.pop("_test_apex", None)

    def test_zone_stats_syncs_rival_rating_and_shield_retries_after_auction_400(self):
        from bot.training.simulator.rival_styles import STYLES

        observed_ratings = []

        class SpyBot:
            def __init__(self, team_id):
                self.team_id = team_id

            def decide_auction(self, engine):
                return 0, None

            def act_playing(self, engine):
                observed_ratings.append((engine.tick, list(engine.store_rating)))

        class AuctionPricingRejectServer(FakeServer):
            def _send(self, method, path, body):
                if method == "PUT" and path.endswith("/pricing") and self.phase == "AUCTION":
                    self.sent.append((method, path, body))
                    return 400, {"error": "pricing only allowed in PLAYING"}
                return super()._send(method, path, body)

            def _script(self):
                auction = {"roundId": 9, "storeName": "North", "currentHighBid": None, "currentLeader": None,
                           "endsAtEpochMs": 2 ** 50, "status": "OPEN"}
                yield from sse("auction", auction)
                self._wait_decision(0)
                self.phase = "AUCTION"
                # Closed while server still reports AUCTION (so early pricing returns 400)
                yield from sse("auction", {**auction, "currentHighBid": 500, "currentLeader": ME, "status": "CLOSED"})
                for _ in range(100):
                    if any(m == "PUT" and p.endswith("/pricing") for m, p, _ in self.sent):
                        break
                    time.sleep(0.01)
                self.phase = "PLAYING"
                market = {"stores": [{"storeId": 11, "rating": 3.0, "inventory": []}]}
                for tick in (1, 2):
                    sz = self._decisions()
                    yield from sse("tick", {"phase": "PLAYING", "tick": tick, "leaderboard": []})
                    yield from sse("zone-stats", {"zones": [{"zoneId": 5, "stores": [
                        {"storeId": 11, "storeName": "North", "rating": 3.0, "ownerTeam": ME},
                        {"storeId": 12, "storeName": "South", "rating": 2.85, "ownerTeam": "Team Alpha"}]}]})
                    yield from sse("market", market)
                    yield from sse("contracts", {"contracts": []})
                    self._wait_decision(sz)
                self.phase = "FINISHED"
                yield from sse("tick", {"phase": "FINISHED", "tick": 3, "leaderboard": []})

        STYLES["_test_spy"] = SpyBot
        try:
            d = tempfile.mkdtemp()
            args = argparse.Namespace(bot="_test_spy", server="http://fake", team=ME, key=KEY, game="g1",
                                      playing_ticks=2, max_contract_fraction=0.5, fallback=None, log_dir=d)
            rc = play_live.run(args, client_cls=AuctionPricingRejectServer)
            self.assertEqual(rc, 0)
            self.assertEqual(len(observed_ratings), 2)
            # Rival store rating (South, id=1) updated live from zone-stats (not frozen at 3.0).
            self.assertEqual(observed_ratings[0][1][1], 2.85)
            with open(os.path.join(d, "http.jsonl"), encoding="utf-8") as f:
                puts = [json.loads(x) for x in f if json.loads(x).get("path") == "/stores/11/pricing"]
            self.assertEqual([(p["status"], p["body"]["price"]) for p in puts], [(400, 60), (200, 60)])
        finally:
            STYLES.pop("_test_spy", None)

    def test_real_apex_end_to_end_with_no_snipe_and_avoid_teams(self):
        for spec in ("rule:apex", "apex"):
            d = tempfile.mkdtemp()
            args = argparse.Namespace(bot=spec, server="http://fake", team=ME, key=KEY, game="g1",
                                      playing_ticks=2, max_contract_fraction=0.5, fallback=None,
                                      no_snipe=True, avoid_teams="Team Alpha", log_dir=d)
            rc = play_live.run(args, client_cls=FakeServer)
            self.assertEqual(rc, 0, spec)
            with open(os.path.join(d, "errors.log"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "", spec)
            with open(os.path.join(d, "decisions.jsonl"), encoding="utf-8") as f:
                dec = [json.loads(line) for line in f]
            self.assertTrue(any(r["kind"] == "auction" for r in dec), (spec, dec))
            self.assertEqual(sum(r["kind"] == "playing" for r in dec), 2, (spec, dec))
            self.assertTrue(all(r["agent"] == "primary" for r in dec), (spec, dec))
            with open(os.path.join(d, "summary.md"), encoding="utf-8") as f:
                summary = f.read()
            self.assertIn("outcome: finished", summary, spec)
            self.assertIn("fallback: no", summary, spec)


class GameWatchTests(unittest.TestCase):
    def test_new_game_detection(self):
        w = play_live.GameWatch({"gameName": "g1", "mapId": 13})
        self.assertIsNone(w.check("AUCTION", 0))
        self.assertIsNone(w.check("PLAYING", 465))
        self.assertIsNone(w.check("PLAYING", 464))  # reconnect replays an older tick: not a new game
        self.assertIn("tick", w.check("PLAYING", 2))
        self.assertIn("identity", play_live.GameWatch({"gameName": "g1", "mapId": 13}).check(
            "AUCTION", 0, {"gameName": "g2", "mapId": 13}))
        w = play_live.GameWatch()
        w.check("PLAYING", 9)
        self.assertIn("after PLAYING", w.check("AUCTION", 9))


if __name__ == "__main__":
    unittest.main()
