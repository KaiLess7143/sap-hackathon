"""Game D: short game (playingTicks 15, default maxContractDurationFraction 0.1) -> max duration 1.
Game E: FIFO among equal offeredPrice queued contracts on one supplier.
Writes logs/game_de.jsonl
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from srlib import SSE, Logger, init_game, req  # noqa: E402

LOG = Logger(os.path.join(os.path.dirname(__file__), "logs", "game_de.jsonl"))


def run_auction(gid, want):
    names = {x["name"]: x["id"] for x in req("GET", "/game/state", team="alpha")["body"]["stores"]}
    seen = set()
    done = {"playing": False}

    def h(ev, data, t):
        if ev == "auction" and data.get("status") == "OPEN" and data["roundId"] not in seen:
            seen.add(data["roundId"])
            sid = names.get(data["storeName"])
            if sid in want:
                req("POST", "/auction/bid", team=want[sid], body={"roundId": data["roundId"], "amount": 100})
        elif ev == "tick":
            LOG.log("sse_tick", game=gid, tick=data["tick"], phase=data["phase"])
    s = SSE("spectator", h)
    s.start()
    time.sleep(0.8)
    for t in set(want.values()):
        req("GET", "/teams/me", team=t)
    req("POST", f"/admin/game/{gid}/start-auction", admin=True)
    while req("GET", "/game/state", team="spectator")["body"]["phase"] != "PLAYING":
        time.sleep(0.03)
    return s


def contract(team, store, sup, qty, price, dur, tag):
    r = req("POST", "/contracts", team=team, body={"supplierId": sup, "storeId": store, "quantityPerTick": qty,
                                                   "offeredPrice": price, "durationTicks": dur})
    LOG.log("contract", tag=tag, team=team, status=r["status"], body=r["body"],
            tick=req("GET", "/game/state", team="spectator")["body"]["tick"])


def contracts_snapshot(team):
    """Read the team's contracts via a fresh SSE snapshot (replaces any existing stream for that key)."""
    got = {}

    def h(ev, data, t):
        if ev == "contracts" and "c" not in got:
            got["c"] = data
    s = SSE(team, h)
    s.start()
    for _ in range(50):
        if "c" in got:
            break
        time.sleep(0.05)
    s.stop = True
    return got.get("c")


def store_inv(team, sid):
    b = req("GET", f"/stores/{sid}", team=team)["body"]
    return sum(i["quantity"] for i in b.get("inventory", []))


def game_d():
    gid = init_game(name="research-D", playingTicks=15, tickIntervalMs=500, auctionRoundDurationSeconds=1,
                    participatingTeamIds=[1])
    run_auction(gid, {10: "alpha"})
    req("PUT", "/stores/10/pricing", team="alpha", body={"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": 66})
    contract("alpha", 10, 2, 10, 18, 2, "D_dur2_expect_400")
    contract("alpha", 10, 2, 10, 18, 1, "D_dur1")
    for _ in range(6):
        time.sleep(0.5)
        LOG.log("D_inv", tick=req("GET", "/game/state", team="spectator")["body"]["tick"], inv=store_inv("alpha", 10))
    LOG.log("D_contracts", c=contracts_snapshot("alpha"))
    req("POST", f"/admin/game/{gid}/cancel", admin=True)
    req("POST", "/admin/reset", admin=True)


def game_e():
    gid = init_game(name="research-E", playingTicks=10, tickIntervalMs=1000, auctionRoundDurationSeconds=1,
                    maxContractDurationFraction=0.5, participatingTeamIds=[1, 2])
    run_auction(gid, {10: "alpha", 7: "beta"})
    for team, sid in (("alpha", 10), ("beta", 7)):
        req("PUT", f"/stores/{sid}/pricing", team=team, body={"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": 66})
    # Pair 1 (supplier 6, cap 793, no blocker): alpha submits first, beta second, same price.
    contract("alpha", 10, 6, 400, 24, 5, "E1_alpha_first")
    contract("beta", 7, 6, 400, 24, 5, "E1_beta_second")
    # Pair 2 (supplier 7, cap 793): blocker active for 2 ticks, then beta (first) vs alpha (second).
    contract("alpha", 10, 7, 793, 25, 2, "E2_block")
    contract("beta", 7, 7, 400, 24, 5, "E2_beta_first")
    contract("alpha", 10, 7, 400, 24, 5, "E2_alpha_second")
    time.sleep(3.6)
    LOG.log("E_after3", tick=req("GET", "/game/state", team="spectator")["body"]["tick"],
            alpha=contracts_snapshot("alpha"), beta=contracts_snapshot("beta"),
            suppliers=req("GET", "/suppliers", team="alpha")["body"])
    req("POST", f"/admin/game/{gid}/cancel", admin=True)
    req("POST", "/admin/reset", admin=True)


if __name__ == "__main__":
    game_d()
    time.sleep(1)
    game_e()
    LOG.log("done")
