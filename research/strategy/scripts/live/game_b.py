"""Game B: ZONE_PARALLEL fallback (cash + store cap) and sub-millisecond deadline probes.
Writes logs/game_b.jsonl
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
from srlib import SSE, Logger, init_game, now_ms, req  # noqa: E402

LOG = Logger(os.path.join(os.path.dirname(__file__), "logs", "game_b.jsonl"))
batches = {}          # endsAt -> list of events
handled = set()
lock = threading.Lock()
st = {"batch_no": 0, "finished": False}
slots = {"alpha": 2, "beta": 2, "gamma": 2, "epsilon": 2, "delta": 1, "zeta": 1, "theta": 1}
OFFS = [-3.0, -2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0]
off_i = [0]


def bid(team, rid, amount, tag=""):
    r = req("POST", "/auction/bid", team=team, body={"roundId": rid, "amount": amount})
    LOG.log("bid", tag=tag, team=team, roundId=rid, amount=amount, status=r["status"], body=r["body"],
            t_send=r["t_send"], t_recv=r["t_recv"])
    return r


def busy_until(t):
    d = (t - now_ms() - 15) / 1000.0
    if d > 0:
        time.sleep(d)
    while now_ms() < t:
        pass


def precise_probe(team, rid, ends, off):
    busy_until(ends + off)
    r = bid(team, rid, 1, tag="precise")
    LOG.log("precise_probe", team=team, roundId=rid, offset=off, status=r["status"],
            code=(r["body"] or {}).get("code") if isinstance(r["body"], dict) else None,
            send_minus_end=r["t_send"] - ends, recv_minus_end=r["t_recv"] - ends)
    if r["status"] == 200:
        slots[team] -= 1


def run_batch(rounds):
    b = st["batch_no"]
    st["batch_no"] += 1
    rounds = sorted(rounds, key=lambda e: e["roundId"])
    ends = rounds[0]["endsAtEpochMs"]
    LOG.log("batch", no=b, rounds=[(e["roundId"], e["storeName"]) for e in rounds], endsAt=ends)
    if b == 0 and len(rounds) >= 2:
        r1, r2 = rounds[0]["roundId"], rounds[1]["roundId"]
        bid("theta", r1, 900, "cash")
        bid("zeta", r2, 50, "cash")
        time.sleep(0.55)
        bid("theta", r2, 800, "cash")   # theta cannot afford both 900+800 with 1000
        slots["theta"] -= 1; slots["zeta"] -= 1
        rest = rounds[2:]
    elif b == 1 and len(rounds) >= 3:
        r3, r4, r5 = (e["roundId"] for e in rounds[:3])
        bid("delta", r5, 10, "cap")
        bid("eta", r3, 300, "cap")
        time.sleep(0.55)
        bid("eta", r4, 200, "cap")
        time.sleep(0.55)
        bid("eta", r5, 100, "cap")       # eta capped at 2 after r3,r4 close
        slots["delta"] -= 1
        rest = rounds[3:]
    else:
        rest = rounds
    ths = []
    for e in rest:
        team = next((t for t, s in slots.items() if s > 0 and t not in [x[0] for x in ths]), None)
        if team is None or off_i[0] >= len(OFFS):
            break
        off = OFFS[off_i[0]]; off_i[0] += 1
        th = threading.Thread(target=precise_probe, args=(team, e["roundId"], ends, off), daemon=True)
        ths.append((team, th))
    for _, th in ths:
        th.start()


def handler(ev, data, t):
    if ev == "auction":
        LOG.log("sse_auction", data=data, t_recv=t)
        if data.get("status") == "OPEN" and data["roundId"] not in handled:
            with lock:
                handled.add(data["roundId"])
                data["_t"] = t
                batches.setdefault(data["endsAtEpochMs"], []).append(data)
        if data.get("status") == "CLOSED":
            LOG.log("round_closed", roundId=data["roundId"], store=data["storeName"], winOutcome=data.get("winOutcome"),
                    leader=data.get("currentLeader"), high=data.get("currentHighBid"),
                    close_recv_minus_end=t - data["endsAtEpochMs"])
    elif ev == "tick":
        LOG.log("sse_tick", data=data, t_recv=t)
        if data["phase"] == "FINISHED":
            st["finished"] = True


def batch_dispatcher():
    seen = set()
    while not st["finished"]:
        time.sleep(0.05)
        with lock:
            ready = [(e, list(v)) for e, v in sorted(batches.items())
                     if e not in seen and now_ms() - v[0]["_t"] > 120]
        for ends, evs in ready:
            seen.add(ends)
            threading.Thread(target=run_batch, args=(evs,), daemon=True).start()


def main():
    gid = init_game(name="research-B", playingTicks=3, tickIntervalMs=500, auctionRoundDurationSeconds=3,
                    startingBalance=1000, auctionStrategy="ZONE_PARALLEL", auctionMaxStoresPerTeam=2)
    LOG.log("game", gid=gid)
    for t in ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta"]:
        req("GET", "/teams/me", team=t)
    SSE("spectator", handler).start()
    time.sleep(1)
    r = req("POST", f"/admin/game/{gid}/start-auction", admin=True)
    LOG.log("start_auction", status=r["status"])
    threading.Thread(target=batch_dispatcher, daemon=True).start()
    while not st["finished"]:
        time.sleep(0.3)
    s = req("GET", "/game/state", team="spectator")["body"]
    LOG.log("final_owners", owners=[(x["id"], x["name"], x["owner"]) for x in s["stores"] if x["owner"]])
    LOG.log("final_balances", lb=req("GET", "/leaderboard", team="alpha")["body"])
    # wrong-phase bid does not consume cooldown? (FINISHED)
    LOG.log("done")


if __name__ == "__main__":
    main()
