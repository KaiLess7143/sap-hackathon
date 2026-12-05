"""Game C: (1) zero-price 'dumping' drags a rival's rating via the zone average;
(2) DELETE /contracts/{foreignId} existence oracle.
Alpha: store 1 (zone 7) price 40; Beta: store 4 (zone 7) NO price (sells at 0). Both stocked.
Writes logs/game_c.jsonl
"""
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(__file__))
from srlib import SSE, Logger, init_game, req  # noqa: E402

LOG = Logger(os.path.join(os.path.dirname(__file__), "logs", "game_c.jsonl"))
st = {"finished": False, "names": {}, "beta_contracts": None, "alpha_contracts": None, "seen": set()}
WANT = {1: "alpha", 4: "beta"}


def spectator(ev, data, t):
    if ev == "auction":
        if data.get("status") == "OPEN" and data["roundId"] not in st["seen"]:
            st["seen"].add(data["roundId"])
            sid = st["names"].get(data["storeName"])
            if sid in WANT:
                r = req("POST", "/auction/bid", team=WANT[sid], body={"roundId": data["roundId"], "amount": 500})
                LOG.log("bid", sid=sid, status=r["status"])
        if data.get("status") == "CLOSED" and st["names"].get(data["storeName"]) == 1:
            r = req("PUT", "/stores/1/pricing", team="alpha",
                    body={"productCategory": "PRODUCE", "qualityTier": "STANDARD", "price": 40})
            LOG.log("price", status=r["status"])
    elif ev == "tick":
        LOG.log("sse_tick", data=data, t_recv=t)
        if data["phase"] == "FINISHED":
            st["finished"] = True
        elif data["tick"] >= 1:
            threading.Thread(target=on_tick, args=(data["tick"],), daemon=True).start()
    elif ev == "zone-stats":
        LOG.log("sse_zone", data=data, t_recv=t)


def team_sse(team):
    def h(ev, data, t):
        if ev == "contracts":
            st[f"{team}_contracts"] = data
            LOG.log(f"{team}_contracts", data=data)
    return h


def on_tick(t):
    snap = {"alpha1": req("GET", "/stores/1", team="alpha")["body"],
            "beta4": req("GET", "/stores/4", team="beta")["body"]}
    LOG.log("snapshot", tick=t, snap=snap)
    if t == 2:
        time.sleep(0.1)
        bc = [c["contractId"] for c in (st["beta_contracts"] or {}).get("contracts", [])]
        ac = [c["contractId"] for c in (st["alpha_contracts"] or {}).get("contracts", [])]
        out = {"alpha_ids": ac, "beta_ids": bc}
        if bc:
            out["alpha_deletes_beta_contract"] = req("DELETE", f"/contracts/{bc[0]}", team="alpha")["body"]
        out["alpha_deletes_missing"] = req("DELETE", "/contracts/987654", team="alpha")["body"]
        LOG.log("delete_oracle", out=out)


def main():
    s = req("GET", "/game/state", team="alpha")["body"]
    st["names"] = {x["name"]: x["id"] for x in s["stores"]}
    gid = init_game(name="research-C", playingTicks=8, auctionRoundDurationSeconds=1, tickIntervalMs=1000,
                    maxContractDurationFraction=0.625, participatingTeamIds=[1, 2])
    for t in ("alpha", "beta"):
        req("GET", "/teams/me", team=t)
    SSE("spectator", spectator).start()
    SSE("alpha", team_sse("alpha")).start()
    SSE("beta", team_sse("beta")).start()
    time.sleep(1)
    req("POST", f"/admin/game/{gid}/start-auction", admin=True)
    while req("GET", "/game/state", team="spectator")["body"]["phase"] != "PLAYING":
        time.sleep(0.03)
    for team, sid in (("alpha", 1), ("beta", 4)):
        r = req("POST", "/contracts", team=team, body={"supplierId": 2, "storeId": sid, "quantityPerTick": 150,
                                                       "offeredPrice": 18, "durationTicks": 5})
        LOG.log("contract", team=team, status=r["status"], body=r["body"])
    while not st["finished"]:
        time.sleep(0.3)
    LOG.log("done")


if __name__ == "__main__":
    main()
