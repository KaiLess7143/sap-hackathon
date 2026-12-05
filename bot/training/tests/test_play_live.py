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
            yield from sse("tick", {"phase": "PLAYING", "tick": tick, "leaderboard": []})
            yield from sse("market", market)
            yield from sse("contracts", {"contracts": []})
        self.phase = "FINISHED"
        yield from sse("tick", {"phase": "FINISHED", "tick": 3, "leaderboard": []})


class PlayLiveTests(unittest.TestCase):
    def test_full_game_logs(self):
        d = tempfile.mkdtemp()
        args = argparse.Namespace(bot="rule:champion", server="http://fake", team=ME, key=KEY, game="g1",
                                  playing_ticks=2, max_contract_fraction=0.5, fallback=None, log_dir=d)
        rc = play_live.run(args, client_cls=FakeServer)
        self.assertEqual(rc, 0)
        texts = {n: open(os.path.join(d, n), encoding="utf-8").read()
                 for n in ("http.jsonl", "events.jsonl", "decisions.jsonl", "errors.log", "summary.md")}
        for name, text in texts.items():
            self.assertNotIn(KEY, text, name)
        self.assertIn("REDACTED", texts["http.jsonl"])
        http = [json.loads(x) for x in texts["http.jsonl"].splitlines()]
        self.assertTrue(all({"method", "path", "status", "ms"} <= set(r) for r in http))
        self.assertIn("/leaderboard", [r["path"] for r in http])
        ev = [json.loads(x) for x in texts["events.jsonl"].splitlines()]
        kinds = {e["kind"] for e in ev}
        self.assertLessEqual({"start", "open", "event", "heartbeat", "parse_error", "closed"}, kinds)
        self.assertEqual([e["event"] for e in ev if e["kind"] == "event"].count("tick"), 3)
        dec = [json.loads(x) for x in texts["decisions.jsonl"].splitlines()]
        self.assertTrue(any(r["kind"] == "auction" for r in dec), (dec[:3], texts["errors.log"][:1500], ev[:12]))
        self.assertEqual(sum(r["kind"] == "playing" for r in dec), 2)
        self.assertTrue(all({"tick", "phase", "obs", "action", "compute_ms", "deadline_margin_ms"} <= set(r) for r in dec))
        self.assertIn("rank: 1 of 2", texts["summary.md"])
        self.assertIn("outcome: finished", texts["summary.md"])
        self.assertEqual(texts["errors.log"], "", texts["errors.log"])


if __name__ == "__main__":
    unittest.main()
