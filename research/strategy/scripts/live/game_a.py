"""Game A: sequential auction timing/cooldown probes + contract/rating/score hypotheses.

Run: python3 game_a.py   (server must be in LOBBY; resets at the end is done by caller)
Writes logs/game_a.jsonl
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
from srlib import SSE, Logger, init_game, now_ms, req, TEAM_NAMES  # noqa: E402

LOG = Logger(os.path.join(os.path.dirname(__file__), "logs", "game_a.jsonl"))
N = 25

DESIRED = {7: "alpha", 10: "alpha", 1: "beta", 4: "gamma", 13: "delta", 5: "epsilon", 23: "epsilon"}
PRICES = {7: 60, 10: 66, 1: 40, 4: 30, 13: 66, 5: 30, 23: 66}
PROBE_STORES = {2, 8, 16, 6, 9, 11, 17, 22, 20, 21}
OFFSETS = [-100, -30, -10, -4, -1, 0, 2, 10, 50]
PROBE_TEAMS = ["zeta", "theta", "eta", "beta", "gamma", "delta"]
probe_wins = {t: 0 for t in PROBE_TEAMS}
probe_slots = {"zeta": 2, "theta": 2, "eta": 2, "beta": 1, "gamma": 1, "delta": 1}

state = {"tick": 0, "phase": "AUCTION", "zone": None, "alpha_contracts": None,
         "rounds_seen": set(), "probe_idx": 0, "cooldown_done": False, "malformed_done": False,
         "store_by_name": {}, "owner_after": {}}
done_cancel = set()
tick_events = {}
lock = threading.Lock()


def L(kind, **kw):
    rec = LOG.log(kind, **kw)
    return rec


# ---------------------------------------------------------------- auction
def bid(team, rid, amount, raw=None):
    if raw is not None:
        r = req("POST", "/auction/bid", team=team, raw_body=raw)
    else:
        r = req("POST", "/auction/bid", team=team, body={"roundId": rid, "amount": amount})
    L("bid", team=team, roundId=rid, amount=amount, raw=raw, status=r["status"], body=r["body"],
      t_send=r["t_send"], t_recv=r["t_recv"], retry_after=r["headers"].get("Retry-After"))
    return r


def sleep_until(t_ms):
    d = (t_ms - now_ms()) / 1000.0
    if d > 0:
        time.sleep(d)


def cooldown_test(rid, ends):
    t0 = now_ms()
    bid("theta", rid, 0)                      # invalid range -> 400, consumes cooldown?
    sleep_until(t0 + 50)
    bid("theta", rid, 10)                     # expect 429
    sleep_until(t0 + 80)
    bid("eta", rid, 10)                       # other team, same IP -> 200
    sleep_until(t0 + 120)
    bid("theta", rid, None, raw='{"roundId": %d, "amount": "11"}' % rid)  # still cooling -> 429
    sleep_until(t0 + 620)
    bid("theta", rid, 11)                     # admitted -> 200
    sleep_until(t0 + 700)
    bid("eta", rid, 12)                       # eta admitted (last admitted at +80) -> 200
    sleep_until(t0 + 750)
    bid("eta", rid, 13)                       # eta cooldown -> 429
    sleep_until(t0 + 1300)
    bid("eta", rid, 13)                       # eta leading -> 409 ALREADY_LEADING
    bid("theta", rid, 12)                     # equal bid -> 400 BID_TOO_LOW


def malformed_test(rid, ends):
    t0 = now_ms()
    bid("zeta", rid, None, raw='{"roundId": %d, "amount": 5.0}' % rid)   # decimal -> 400
    sleep_until(t0 + 60)
    r = bid("zeta", rid, 5)                                               # expect 429 if malformed consumed
    sleep_until(t0 + 560)
    bid("zeta", rid, None, raw='not json')                                # garbage -> 400
    sleep_until(t0 + 620)
    bid("zeta", rid, 5)                                                   # expect 429
    # leave round unwon unless accepted later; do not bid again


def probe(rid, ends, offset):
    team = next((t for t in PROBE_TEAMS if probe_wins[t] < probe_slots[t]), None)
    sleep_until(ends + offset)
    r = bid(team, rid, 100)
    L("probe", roundId=rid, team=team, offset=offset, endsAt=ends, status=r["status"],
      code=(r["body"] or {}).get("code") if isinstance(r["body"], dict) else None,
      send_minus_end=r["t_send"] - ends, recv_minus_end=r["t_recv"] - ends)
    if r["status"] == 200:
        probe_wins[team] += 1


def handle_round(ev):
    rid, name, ends = ev["roundId"], ev["storeName"], ev["endsAtEpochMs"]
    sid = state["store_by_name"].get(name)
    if sid in DESIRED:
        team = DESIRED[sid]
        bid(team, rid, 1000)
    elif sid in PROBE_STORES:
        if not state["cooldown_done"]:
            state["cooldown_done"] = True
            cooldown_test(rid, ends)
            probe_wins["eta"] += 1  # eta expected winner
        elif not state["malformed_done"]:
            state["malformed_done"] = True
            malformed_test(rid, ends)
            # zeta may win with bid 5 if any accepted
        elif state["probe_idx"] < len(OFFSETS):
            off = OFFSETS[state["probe_idx"]]
            state["probe_idx"] += 1
            probe(rid, ends, off)


def spectator_handler(ev, data, t):
    if ev == "auction":
        L("sse_auction", data=data, t_recv=t)
        if data.get("status") == "OPEN" and data["roundId"] not in state["rounds_seen"]:
            state["rounds_seen"].add(data["roundId"])
            threading.Thread(target=handle_round, args=(data,), daemon=True).start()
        if data.get("status") == "CLOSED":
            L("round_closed", roundId=data["roundId"], store=data["storeName"],
              close_recv_minus_end=t - data["endsAtEpochMs"], winOutcome=data.get("winOutcome"),
              leader=data.get("currentLeader"), high=data.get("currentHighBid"))
            sid = state["store_by_name"].get(data["storeName"])
            if sid in PRICES:
                threading.Thread(target=set_price_after_close, args=(sid,), daemon=True).start()
    elif ev == "tick":
        L("sse_tick", data=data, t_recv=t)
        with lock:
            state["tick"] = data["tick"]
            state["phase"] = data["phase"]
            tick_events[data["tick"]] = data
        threading.Thread(target=on_tick, args=(data["tick"], data["phase"]), daemon=True).start()
    elif ev == "zone-stats":
        L("sse_zone", data=data, t_recv=t)
        state["zone"] = data
    else:
        L("sse_other", ev=ev, data=data, t_recv=t)


def set_price_after_close(sid):
    team = DESIRED[sid]
    r = req("PUT", f"/stores/{sid}/pricing", team=team,
            body={"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": PRICES[sid]})
    L("set_price", store=sid, team=team, price=PRICES[sid], status=r["status"], body=r["body"])


def alpha_handler(ev, data, t):
    if ev == "contracts":
        state["alpha_contracts"] = data
        L("alpha_contracts", data=data, t_recv=t, tick=state["tick"])
    elif ev == "market":
        L("alpha_market", data=data, t_recv=t, tick=state["tick"])


# ---------------------------------------------------------------- playing
def contract(team, store, sup, qty, price, dur, tag):
    r = req("POST", "/contracts", team=team, body={"supplierId": sup, "storeId": store, "quantityPerTick": qty,
                                                   "offeredPrice": price, "durationTicks": dur})
    L("contract_submit", tag=tag, team=team, store=store, sup=sup, qty=qty, price=price, dur=dur,
      status=r["status"], body=r["body"], tick=state["tick"])
    return r


def balance(team):
    return req("GET", "/teams/me", team=team)["body"]["balance"]


def cancel(team, cid, tag, c):
    tick_before = req("GET", "/game/state", team="spectator")["body"]["tick"]
    b0 = balance(team)
    r = req("DELETE", f"/contracts/{cid}", team=team)
    b1 = balance(team)
    tick_after = req("GET", "/game/state", team="spectator")["body"]["tick"]
    L("cancel", tag=tag, team=team, cid=cid, status=r["status"], body=r["body"], bal_before=b0, bal_after=b1,
      refund=b1 - b0, tick_before=tick_before, tick_after=tick_after, contract=c)


def supply(t):
    contract("alpha", 7, 1, 60, 23, 5, "supply7")
    contract("beta", 1, 1, 80, 23, 5, "supply1")
    contract("epsilon", 5, 4, 300, 19, 5, "supply5")


def snapshot(t):
    snap = {}
    for team, sid in [("alpha", 10), ("alpha", 7), ("beta", 1), ("gamma", 4), ("delta", 13), ("epsilon", 5),
                      ("epsilon", 23), ("alpha", 1), ("alpha", 13)]:
        snap[f"{team}:{sid}"] = req("GET", f"/stores/{sid}", team=team)["body"]
    for team in ["zeta", "theta", "eta"]:
        for sid, owner in state["owner_after"].items():
            if owner == TEAM_NAMES[team]:
                snap[f"{team}:{sid}"] = req("GET", f"/stores/{sid}", team=team)["body"]
    snap["alpha_balance"] = balance("alpha")
    snap["suppliers"] = req("GET", "/suppliers", team="alpha")["body"]
    L("snapshot", tick=t, snap=snap)


def on_tick(t, phase):
    if phase == "FINISHED":
        final(t)
        return
    # contract-cancellation rules for alpha (based on latest contracts event = state after tick t)
    time.sleep(0.05)  # let the contracts event for this tick arrive
    cs = (state["alpha_contracts"] or {}).get("contracts", [])
    for c in cs:
        key = (c["storeId"], c["supplierId"], c["quantityPerTick"], c["durationTicks"])
        cid = c["contractId"]
        if cid in done_cancel:
            continue
        if key == (10, 3, 3, 5) and c["status"] == "ACTIVE" and t == c["endTick"] - 1:
            done_cancel.add(cid); cancel("alpha", cid, "C_B_before_last_delivery", c)
        elif key == (10, 2, 1, 2) and c["status"] == "ACTIVE":
            done_cancel.add(cid); cancel("alpha", cid, "C_E_D2_active_penalty", c)
        elif key == (10, 7, 5, 5) and c["status"] == "ACTIVE" and c["startTick"] is not None and t == c["startTick"] + 1:
            done_cancel.add(cid); cancel("alpha", cid, "Q_wait1_after_1_delivery", c)
        elif key == (10, 7, 4, 5) and c["status"] == "QUEUED":
            done_cancel.add(cid); cancel("alpha", cid, "Q_wait2_queued", c)
    if t % 4 == 0 and t <= N - 5:
        supply(t)
    if t == 3:
        contract("alpha", 7, 7, 793, 25, 2, "Q_block")
        contract("alpha", 10, 7, 5, 24, 5, "Q_wait1")
        contract("alpha", 10, 7, 4, 24, 5, "Q_wait2")
    if t == 5:
        info_leak_checks()
    if t == N - 3:
        contract("delta", 13, 2, 10, 18, 5, "final_X")
    if t == N - 1:
        contract("delta", 13, 2, 1, 18, 5, "final_Y")
    snapshot(t)


def info_leak_checks():
    out = {}
    out["alpha_reads_store1"] = req("GET", "/stores/1", team="alpha")["body"]
    st = req("GET", "/game/state", team="alpha")["body"]
    out["alpha_state_store1"] = [s for s in st["stores"] if s["id"] == 1]
    out["flags"] = {k: st.get(k) for k in ("storeRevenueVisible", "storeRevenueSummaryVisible", "supplierAssociationsVisible")}
    out["supplier_links_alpha"] = req("GET", "/admin/supplier-links", team="alpha")
    out["supplier_links_spectator"] = req("GET", "/admin/supplier-links", team="spectator")["body"]
    out["spectator_state_store1"] = [s for s in req("GET", "/game/state", team="spectator")["body"]["stores"] if s["id"] == 1]
    ids = [c["contractId"] for c in (state["alpha_contracts"] or {}).get("contracts", [])]
    out["alpha_ids"] = ids
    if ids:
        foreign = min(ids) - 1
        out["delete_foreign"] = req("DELETE", f"/contracts/{foreign}", team="alpha")
        out["delete_nonexistent"] = req("DELETE", "/contracts/999999", team="alpha")
    L("info_leak", out=out)


def final(t):
    time.sleep(0.3)
    lb = req("GET", "/leaderboard", team="alpha")["body"]
    L("final_leaderboard", lb=lb, tick=t)
    r = contract("delta", 13, 2, 1, 18, 1, "after_finish")
    snapshot(t)
    state["finished"] = True


def main():
    st = req("GET", "/game/state", team="alpha")["body"]
    state["store_by_name"] = {s["name"]: s["id"] for s in st["stores"]}
    gid = init_game(name="research-A", playingTicks=N, maxContractDurationFraction=0.2,
                    auctionRoundDurationSeconds=2, tickIntervalMs=1000)
    L("game", gid=gid)
    for t in ["alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta"]:
        req("GET", "/teams/me", team=t)
    SSE("spectator", spectator_handler).start()
    SSE("alpha", alpha_handler).start()
    time.sleep(1.0)
    r = req("POST", f"/admin/game/{gid}/start-auction", admin=True)
    L("start_auction", status=r["status"], body=r["body"])
    # wait for PLAYING
    while True:
        s = req("GET", "/game/state", team="spectator")["body"]
        if s["phase"] == "PLAYING":
            L("playing_detected", tick=s["tick"], stores=[(x["id"], x["owner"]) for x in s["stores"] if x["owner"]])
            state["owner_after"] = {x["id"]: x["owner"] for x in s["stores"] if x["owner"]}
            break
        time.sleep(0.03)
    # initial contracts (tick 0 ideally)
    contract("alpha", 10, 3, 7, 22, 5, "C_A_hold")
    contract("alpha", 10, 3, 3, 22, 5, "C_B_cancel")
    contract("alpha", 10, 2, 1, 18, 1, "C_D_D1_hold")
    contract("alpha", 10, 2, 1, 18, 2, "C_E_D2")
    supply(0)
    for sid, owner in state["owner_after"].items():
        if owner == "Team Zeta":
            contract("zeta", sid, 2, 20, 18, 5, "zeta_noprice")
            break
    while not state.get("finished"):
        time.sleep(0.5)
    time.sleep(1)
    L("done")


if __name__ == "__main__":
    main()
