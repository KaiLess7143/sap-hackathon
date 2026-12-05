"""Play two play_live bots (rule:champion vs a rival style) on a REAL local upstream server.

Server must already run with the local profile (seeded teams alpha/beta). Creates a short game with
10 s auction rounds, starts both launchers (keys via env only), starts the auction, waits for both.
    python -m bot.training.real_check --base-url http://localhost:8080 --out runs/live
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

from .live import DEFAULT_KEYS, Client


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://localhost:8080")
    p.add_argument("--out", default="runs/live")
    p.add_argument("--rival", default="rule:price_cutter")
    p.add_argument("--playing-ticks", type=int, default=8)
    p.add_argument("--tick-ms", type=int, default=1000)
    p.add_argument("--admin-secret", default="changeme-local")
    a = p.parse_args()
    admin = Client(a.base_url, admin_secret=a.admin_secret)
    keys = DEFAULT_KEYS[:2]
    names = [Client(a.base_url, api_key=k).get("/teams/me")["teamName"] for k in keys]
    ids = {t["name"]: t["id"] for t in admin.get("/admin/teams")}
    init = {"name": "play_live real check", "tickIntervalMs": a.tick_ms, "playingTicks": a.playing_ticks,
            "auctionRoundDurationSeconds": 10, "startingBalance": 100000,
            "participatingTeamIds": [ids[n] for n in names], "mapId": None}
    status, body = admin.request("POST", "/admin/game/init", init)
    if status != 200:
        raise SystemExit(f"init -> {status}: {body}")
    gid = body["gameId"]
    status, body = admin.request("POST", f"/admin/game/{gid}/publish")
    if status != 200:
        raise SystemExit(f"publish -> {status}: {body}")
    procs = []
    for bot, tag, key, name in zip(("rule:champion", a.rival), ("champion", "rival"), keys, names):
        cmd = [sys.executable, "-m", "bot.training.play_live", "--bot", bot, "--server", a.base_url,
               "--team", name, "--game", str(gid), "--playing-ticks", str(a.playing_ticks),
               "--log-dir", os.path.join(a.out, f"real-check-{tag}")]
        procs.append(subprocess.Popen(cmd, env={**os.environ, "SPICERUSH_API_KEY": key}))
    time.sleep(5)  # both identify and open their streams in LOBBY
    status, body = admin.request("POST", f"/admin/game/{gid}/start-auction")
    if status != 200:
        raise SystemExit(f"start-auction -> {status}: {body}")
    codes = [pr.wait(timeout=900) for pr in procs]
    print("exit codes", codes)
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
