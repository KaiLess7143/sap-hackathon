"""One full game on the hackathon's own server (SpiceRush repo, local profile, Default map).

Start the server first (SpiceRush/game-server: mvn spring-boot:run -Dspring-boot.run.profiles=local),
then from the sap-hackathon root:
    PYTHONPATH=. python openspec/changes/catalog-strategies/real-field/local_server.py --out DIR
Creates 20 local teams, one live bot process each (bot.training.play_live), runs the auction and the
playing ticks, and writes DIR/result.json. Team keys stay in memory and in the bots' environment."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SERVER = "http://localhost:8080"  # local only: the demo admin secret below is public
ADMIN = {"X-Admin-Secret": "changeme-local", "Content-Type": "application/json"}
BOTS = ["winner", "climber", "climber", "bargain_hunter_live", "queue_jumper_live", "rival_reader_live",
        "rival_reader", "rival_reader", "queue_jumper_t500", "queue_jumper_t500", "bargain_hunter_t500",
        "bargain_hunter_t500", "champion", "champion", "two_store", "sniper", "adaptive_snipe_t500",
        "secure_first", "value_aggr", "margin_shield"]


def admin(method: str, path: str, body=None):
    request = urllib.request.Request(SERVER + path, method=method, headers=ADMIN,
                                     data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=20) as response:
        text = response.read()
    return json.loads(text) if text else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--tick-ms", type=int, default=1000)
    parser.add_argument("--auction-seconds", type=int, default=10)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    teams = admin("POST", "/admin/teams/bulk", {"count": len(BOTS)})
    game = admin("POST", "/admin/game/init", {
        "name": "local default map", "tickIntervalMs": args.tick_ms, "playingTicks": args.ticks,
        "auctionRoundDurationSeconds": args.auction_seconds, "startingBalance": 100_000,
        "participatingTeamIds": [t["id"] for t in teams], "mapId": None})
    gid = game["gameId"]
    admin("POST", f"/admin/game/{gid}/publish")
    processes = []
    for i, (bot, team) in enumerate(zip(BOTS, teams)):
        log = open(out / f"{i:02d}-{bot}.out", "w")
        command = [sys.executable, "-m", "bot.training.play_live", "--bot", f"rule:{bot}", "--server", SERVER,
                   "--team", team["name"], "--playing-ticks", str(args.ticks), "--no-snipe",
                   "--log-dir", str(out / "logs" / f"{i:02d}-{bot}")]
        processes.append(subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                          env={**os.environ, "SPICERUSH_API_KEY": team["apiKey"]}))
    time.sleep(8)
    print("bots running:", sum(p.poll() is None for p in processes), flush=True)
    admin("POST", f"/admin/game/{gid}/start-auction")
    started, phase = time.time(), ""
    while True:
        status = admin("GET", f"/admin/game/{gid}/status")
        now = status.get("phase") or status.get("status")
        if now != phase:
            phase = now
            print(f"{time.time() - started:5.0f}s {phase}", flush=True)
        if phase in ("FINISHED", "CANCELLED") or time.time() - started > 1800:
            break
        time.sleep(5)
    time.sleep(10)
    for process in processes:
        process.terminate()
    results = admin("GET", f"/admin/game/{gid}/results")
    names = {t["name"]: bot for t, bot in zip(teams, BOTS)}
    (out / "result.json").write_text(json.dumps({"bots": names, "results": results}, indent=1))
    print(json.dumps(results)[:600], flush=True)


if __name__ == "__main__":
    main()
