"""Start a browser-visible Java game with Winner and 19 distinct opponents.

Keys are received in memory from the local admin API and passed to child
processes through their environment. They are never printed or written here.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SERVER = os.environ.get("SPICERUSH_LOCAL_SERVER", "http://localhost:8081")
ADMIN_SECRET = os.environ.get("SPICERUSH_ADMIN_SECRET")
if not ADMIN_SECRET:
    raise SystemExit("Set SPICERUSH_ADMIN_SECRET in the environment (local demo default: changeme-local).")

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(os.environ.get("WINNER_LIVE_OUT", "/tmp/winner-local-live"))
ROSTER = [
    ("Winner Current", "winner"), ("Diana", "diana"), ("Apex", "apex"),
    ("Playbot Smart", "playbot_smart"), ("Sniper", "sniper"), ("Sniper T500", "sniper_t500"),
    ("Adaptive Snipe", "adaptive_snipe"), ("Adaptive Snipe T500", "adaptive_snipe_t500"),
    ("Adaptive Incremental", "adaptive_inc"), ("Monopoly Hunter", "monopoly_hunter"),
    ("BigZone Fighter", "bigzone_fighter"), ("Rival Reader", "rival_reader"),
    ("Queue Jumper T500", "queue_jumper_t500"), ("Bargain Hunter T500", "bargain_hunter_t500"),
    ("Two Store", "two_store"), ("Value Aggressive", "value_aggr"),
    ("Cash Fortress", "cash_fortress"), ("Zone Portfolio", "zone_portfolio"),
    ("Champion", "champion"), ("Secure First", "secure_first"),
]


def admin(method: str, path: str, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        SERVER + path, method=method,
        headers={"X-Admin-Secret": ADMIN_SECRET, "Content-Type": "application/json"}, data=data)
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = response.read()
    return json.loads(payload) if payload else None


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    teams = admin("POST", "/admin/teams/named-bulk", {"names": [name for name, _ in ROSTER]})
    game = admin("POST", "/admin/game/init", {
        "name": "Winner live monitor - 20 distinct bots", "tickIntervalMs": 500,
        "playingTicks": 500, "auctionRoundDurationSeconds": 10,
        "startingBalance": 100_000, "participatingTeamIds": [team["id"] for team in teams],
        "mapId": None,
    })
    game_id = game["gameId"]
    admin("POST", f"/admin/game/{game_id}/publish")
    print(f"GAME_CREATED id={game_id} teams={len(teams)} browser={SERVER}/player/index.html", flush=True)

    children = []
    logs = []
    for (team_name, style), team in zip(ROSTER, teams):
        log_path = OUT / (style + ".log")
        log = open(log_path, "w", encoding="utf-8")
        logs.append(log)
        env = {**os.environ, "SPICERUSH_API_KEY": team["apiKey"], "PYTHONPATH": str(ROOT)}
        cmd = [sys.executable, "-u", "-m", "bot.training.play_live", "--bot", f"rule:{style}",
               "--server", SERVER, "--team", team_name, "--playing-ticks", "500",
               "--log-dir", str(OUT / "logs" / style)]
        children.append((team_name, subprocess.Popen(cmd, cwd=ROOT, env=env,
                                                      stdout=log, stderr=subprocess.STDOUT)))

    try:
        deadline = time.time() + 90
        expected = {name for name, _ in ROSTER}
        while time.time() < deadline:
            status = admin("GET", "/admin/status")
            lobby = {row["name"] for row in status.get("lobby", []) if row.get("connected")}
            connected = len(expected & lobby)
            exited = [(name, p.returncode) for name, p in children if p.poll() is not None]
            print(f"LOBBY connected={connected}/{len(expected)}", flush=True)
            if connected == len(expected):
                break
            if exited:
                print("BOT_EXITED " + ",".join(f"{name}:{code}" for name, code in exited), flush=True)
                raise RuntimeError("a bot exited before the game started")
            time.sleep(2)
        else:
            raise TimeoutError("not all 20 bots connected within 90 seconds")

        admin("POST", f"/admin/game/{game_id}/start-auction")
        print(f"LIVE_STARTED id={game_id} phase=AUCTION teams={len(ROSTER)}", flush=True)
        previous = None
        while True:
            status = admin("GET", f"/admin/game/{game_id}/status")
            state = (status.get("phase") or status.get("status"), status.get("tick", 0))
            if state != previous:
                print(f"LIVE_PROGRESS id={game_id} phase={state[0]} tick={state[1]}", flush=True)
                previous = state
            if state[0] in ("FINISHED", "CANCELLED"):
                break
            time.sleep(3)
        results = admin("GET", f"/admin/game/{game_id}/results")
        (OUT / "results.json").write_text(json.dumps({"game_id": game_id, "results": results}, indent=2))
        print(f"LIVE_FINISHED id={game_id} results={OUT / 'results.json'}", flush=True)
    finally:
        for name, process in children:
            if process.poll() is None:
                process.terminate()
        for _, process in children:
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
        for log in logs:
            log.close()


if __name__ == "__main__":
    main()
