"""Minimal stdlib client for the local SpiceRush server (research/testing only)."""
import json
import threading
import time
import urllib.error
import urllib.request

BASE = "http://localhost:8080"
ADMIN = "changeme-local"
KEYS = {
    "alpha": "alpha-key-0000000100000000000000",
    "beta": "beta-key-00000000200000000000000",
    "gamma": "gamma-key-0000000300000000000000",
    "delta": "delta-key-0000000400000000000000",
    "epsilon": "epsilon-key-00000050000000000000",
    "zeta": "zeta-key-00000006000000000000000",
    "eta": "eta-key-000000007000000000000000",
    "theta": "theta-key-0000000800000000000000",
    "spectator": "spectator00000000000000000000000",
}
TEAM_IDS = {"alpha": 1, "beta": 2, "gamma": 3, "delta": 4, "epsilon": 5, "zeta": 7, "eta": 8, "theta": 9}
TEAM_NAMES = {"alpha": "Team Alpha", "beta": "Team Beta", "gamma": "Team Gamma", "delta": "Team Delta",
              "epsilon": "Team Epsilon", "zeta": "Team Zeta", "eta": "Team Eta", "theta": "Team Theta"}


def now_ms():
    return time.time() * 1000.0


def req(method, path, team=None, body=None, admin=False, raw_body=None, timeout=10):
    """Returns dict(status, body, t_send, t_recv, headers)."""
    headers = {}
    if team:
        headers["X-Api-Key"] = KEYS[team]
    if admin:
        headers["X-Admin-Secret"] = ADMIN
    data = None
    if raw_body is not None:
        data = raw_body.encode()
        headers["Content-Type"] = "application/json"
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    t0 = now_ms()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            txt = resp.read().decode()
            status = resp.status
            hdrs = dict(resp.headers)
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        status = e.code
        hdrs = dict(e.headers)
    t1 = now_ms()
    try:
        parsed = json.loads(txt) if txt else None
    except ValueError:
        parsed = txt
    return {"status": status, "body": parsed, "t_send": t0, "t_recv": t1, "headers": hdrs}


class Logger:
    def __init__(self, path):
        self.f = open(path, "a")
        self.lock = threading.Lock()

    def log(self, kind, **kw):
        rec = {"t": now_ms(), "kind": kind}
        rec.update(kw)
        with self.lock:
            self.f.write(json.dumps(rec, default=str) + "\n")
            self.f.flush()
        return rec


class SSE(threading.Thread):
    """Reads /stream for one identity; calls handler(event_name, data, t_recv)."""

    def __init__(self, team, handler, admin=False):
        super().__init__(daemon=True)
        self.team, self.handler, self.admin = team, handler, admin
        self.stop = False

    def run(self):
        headers = {"Accept": "text/event-stream"}
        if self.admin:
            headers["X-Admin-Secret"] = ADMIN
        else:
            headers["X-Api-Key"] = KEYS[self.team]
        r = urllib.request.Request(BASE + "/stream", headers=headers)
        resp = urllib.request.urlopen(r, timeout=3600)
        ev, data = None, []
        while not self.stop:
            line = resp.readline()
            if not line:
                break
            line = line.decode().rstrip("\r\n")
            if line == "":
                if ev or data:
                    try:
                        d = json.loads("\n".join(data)) if data else None
                    except ValueError:
                        d = "\n".join(data)
                    try:
                        self.handler(ev, d, now_ms())
                    except Exception as e:  # keep reading
                        print("handler error", e)
                ev, data = None, []
            elif line.startswith("event:"):
                ev = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].lstrip())


def init_game(**over):
    body = {
        "name": over.pop("name", "research"),
        "tickIntervalMs": 1000,
        "playingTicks": 25,
        "auctionRoundDurationSeconds": 2,
        "startingBalance": 1000000,
        "participatingTeamIds": [1, 2, 3, 4, 5, 7, 8, 9],
        "mapId": None,
    }
    body.update(over)
    r = req("POST", "/admin/game/init", admin=True, body=body)
    assert r["status"] in (200, 201), r
    gid = r["body"]["gameId"]
    p = req("POST", f"/admin/game/{gid}/publish", admin=True)
    assert p["status"] in (200, 204), p
    return gid
