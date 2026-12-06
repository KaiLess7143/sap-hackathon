"""Independent last-resort guard: guarantee we own >=1 store by the end of the auction.

REST only (never opens /stream: a second stream would kick the main bot's). The server exposes no REST
endpoint for the open auction round, so the round id is probed: POST /auction/bid on candidate ids; a 400
"current high bid of N" reply identifies the open round and its high bid.

Run: SPICERUSH_API_KEY=... python -m bot.training.fallback_guard --server https://sap-hackathon-2026.durlea.com
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) spicerush-guard/1.0"
SAFETY = 5_000


def decide(phase: str, owned: int, unowned: int, last_rounds: int = 3) -> bool:
    """True when we must bid now: in AUCTION, storeless, and only the last `last_rounds` stores remain."""
    return phase == "AUCTION" and owned == 0 and unowned <= last_rounds


def bid_amount(balance: int, high: int, last_round: bool, min_bid: int = 1) -> int:
    if last_round:
        return balance - SAFETY
    return min(balance - SAFETY, max(min_bid, high + max(1_000, int(0.15 * high))))


class Api:
    def __init__(self, server: str, key: str):
        self.server, self.headers = server.rstrip("/"), {"User-Agent": UA, "X-Api-Key": key, "Content-Type": "application/json"}

    def call(self, method: str, path: str, body=None):
        req = urllib.request.Request(self.server + path, method=method, headers=self.headers,
                                     data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read()
                return r.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, json.loads(raw)
            except ValueError:
                return e.code, raw.decode(errors="replace")


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S"), "GUARD", msg, flush=True)


def run(api: Api, poll_s: float = 1.0) -> int:
    offset, tries = None, 0  # round id = closed_count + 1 + offset, learned from the first hit
    while True:
        try:
            st, state = api.call("GET", "/game/state")
            if st != 200:
                raise RuntimeError(f"/game/state {st}")
            phase = state["phase"]
            if phase in ("PLAYING", "FINISHED"):
                log(f"phase={phase}, exit")
                return 0
            if phase != "AUCTION":
                time.sleep(poll_s)
                continue
            _, me = api.call("GET", "/teams/me")
            stores = state.get("stores") or []
            owned = sum(1 for s in stores if s.get("owner") == me["teamName"])
            unowned = sum(1 for s in stores if not s.get("owner"))
            if not decide(phase, owned, unowned):
                if owned:
                    log(f"own {owned} store(s), nothing to do")
                time.sleep(poll_s)
                continue
            balance, min_bid = int(me["balance"]), int(state.get("auctionSettings", {}).get("minBid", 1))
            last = unowned <= 1
            guess = len(stores) - unowned + 1
            cands = [guess + offset] if offset is not None else [guess + d for d in (0, 1, -1, 2, -2, 3, -3)]
            for rid in cands:
                amount = bid_amount(balance, 0, last, min_bid)
                st, body = api.call("POST", "/auction/bid", {"roundId": rid, "amount": amount})
                log(f"bid round={rid} amount={amount} unowned={unowned} -> {st} {body}")
                if st == 200:
                    offset = rid - guess
                    break
                m = re.search(r"current high bid of (\d+)", str(body))
                if m:  # open round found: outbid by 15%
                    offset = rid - guess
                    amount = bid_amount(balance, int(m.group(1)), last, min_bid)
                    st, body = api.call("POST", "/auction/bid", {"roundId": rid, "amount": amount})
                    log(f"bid round={rid} amount={amount} -> {st} {body}")
                    break
                time.sleep(0.55)  # per-team bid cooldown is 500 ms
        except Exception as exc:  # noqa: BLE001 - guard must keep running
            log(f"error {exc!r}")
        time.sleep(poll_s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", required=True)
    ap.add_argument("--poll", type=float, default=1.0)
    a = ap.parse_args()
    raise SystemExit(run(Api(a.server, os.environ["SPICERUSH_API_KEY"]), a.poll))


if __name__ == "__main__":
    main()
