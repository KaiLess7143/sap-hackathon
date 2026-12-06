#!/usr/bin/env python3
"""Conservative, offline post-game reserve tuner for the live bots.

The default mode only emits recommendations and audit records.  ``--apply`` is
required before writing the next ``runs/live-params`` snapshots.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs" / "live"
OUT = ROOT / "runs" / "live-params"
LEDGER = OUT / "tune-ledger.json"
JOURNAL = ROOT / "svai"
MIN_RUN = "20261206T043656Z-"


def atomic_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, indent=2, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def summary(path: Path) -> dict:
    out = {}
    text = path.read_text(encoding="utf-8", errors="replace")
    for key, val in re.findall(r"^- ([a-z ]+):\s*(.*)$", text, re.M):
        out[key.strip()] = val.strip()
    m = re.search(r"final score:\s*([0-9.]+)\s+rank:\s*([0-9]+)\s+of\s+([0-9]+)", text)
    if m:
        out.update(score=float(m.group(1)), rank=int(m.group(2)), field=int(m.group(3)))
    return out


def team_identity(run: Path, expected: str) -> bool:
    p = run / "http.jsonl"
    if not p.exists():
        return False
    found = set()
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            x = json.loads(line)
            if x.get("method") == "GET" and x.get("path") == "/teams/me":
                reply = x.get("reply") or {}
                if isinstance(reply, dict):
                    found.add(reply.get("teamName"))
                    found.add(reply.get("displayName"))
        except ValueError:
            continue
    found.discard(None)
    allowed = {expected}
    if expected == "Rival Leader":
        allowed.add("RivalLeader")  # launcher naming has used both spellings
    return len(found) == 1 and next(iter(found)) in allowed


def game_observations(run: Path, team: str) -> tuple[float | None, int]:
    first_playing = None
    final_stores = 0
    # decisions.jsonl records the observation actually used by the bot; use it
    # for the first PLAYING balance and final store list when available.
    decision_path = run / "decisions.jsonl"
    lines = decision_path.read_text(encoding="utf-8", errors="replace").splitlines() if decision_path.exists() else []
    for line in lines:
        try:
            x = json.loads(line)
            obs = x.get("obs") or {}
            if obs.get("phase") == "PLAYING":
                if first_playing is None and isinstance(obs.get("balance"), (int, float)):
                    first_playing = float(obs["balance"])
                if isinstance(obs.get("stores"), list):
                    final_stores = len(obs["stores"])
        except (ValueError, TypeError):
            continue
    if lines:
        return first_playing, final_stores
    p = run / "events.jsonl"
    if not p.exists(): return None, 0
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            x = json.loads(line); parsed = x.get("parsed")
            if not isinstance(parsed, dict):
                raw = x.get("raw"); parsed = json.loads(raw) if isinstance(raw, str) else None
            if parsed.get("phase") == "PLAYING" and first_playing is None:
                for row in parsed.get("leaderboard", []):
                    if row.get("teamName") == team and isinstance(row.get("balance"), (int, float)):
                        first_playing = float(row["balance"]); break
        except (ValueError, TypeError): pass
    return first_playing, final_stores


def load_ledger() -> dict:
    x = read_json(LEDGER)
    return x if isinstance(x, dict) else {"processed": {}}


def inspect(run: Path, ledger: dict, apply: bool) -> dict:
    name = run.name
    if name in ledger.get("processed", {}):
        return {"run": name, "status": "already_processed"}
    params = read_json(run / "parameters.json")
    sm = run / "summary.md"
    if not sm.exists() or not isinstance(params, dict):
        return {"run": name, "status": "not_ready"}
    s = summary(sm)
    if s.get("outcome", "").lower() != "finished":
        return {"run": name, "status": "not_finished"}
    if not isinstance(s.get("score"), (int, float)) or float(s["score"]) == 0 or int(s.get("rank", 99)) < 1:
        return {"run": name, "status": "invalid_summary"}
    bot = params.get("bot")
    expected = {"rule:winner": "Echipa 13", "rule:apex": "Rival Leader"}.get(bot)
    if not expected or not team_identity(run, expected):
        return {"run": name, "status": "identity_mismatch"}
    tick = 0
    for line in (run / "events.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            x = json.loads(line); p = x.get("parsed") or json.loads(x.get("raw", "{}"))
            if x.get("kind") == "event" and x.get("event") == "tick" and isinstance(p, dict) and p.get("phase") == "FINISHED":
                tick = max(tick, int(p.get("tick", 0)))
        except (ValueError, TypeError): pass
    if tick < 500:
        return {"run": name, "status": "not_complete", "tick": tick}
    cash, stores = game_observations(run, expected)
    effective = params.get("effective")
    old = {k: effective[k] for k in ("keep", "first_max", "working_cash_fraction") if isinstance(effective, dict) and k in effective}
    if not old:
        return {"run": name, "status": "bad_parameters"}
    change = None
    reason = "no change"
    if stores == 0:
        reason = "no stores: diagnostic only; do not tighten reserve"
    elif int(s.get("rank", 99)) > 7 and cash is not None and cash < 10000:
        if bot == "rule:winner" and "keep" in old:
            new = min(20000, float(old.get("keep", 0)) + 5000)
            change = {"keep": int(new)} if new != float(old.get("keep", 0)) else None
        elif bot == "rule:apex" and "working_cash_fraction" in old:
            new = min(.25, round(float(old.get("working_cash_fraction", .08)) + .05, 2))
            change = {"working_cash_fraction": new} if new != float(old.get("working_cash_fraction", .08)) else None
        reason = "rank > 7 and first PLAYING cash < 10000" if change else "reserve already at bound"
    elif int(s.get("rank", 99)) <= 7:
        reason = "top 7: leave parameters unchanged"
    else:
        reason = "no reserve trigger"
    result = {"run": name, "status": "recommendation", "bot": bot, "rank": s["rank"], "first_playing_balance": cash, "stores": stores, "reason": reason, "change": change}
    if change and apply:
        target = OUT / ("winner.json" if bot == "rule:winner" else "apex.json")
        current = read_json(target)
        snaprev = str(params.get("revision", "")); currev = str((current or {}).get("revision", ""))
        if current is not None and currev != snaprev:
            result.update(status="skipped_newer_revision", reason="newer revision already written")
        else:
            overrides = dict(params.get("overrides") or {})
            overrides.update(change)
            atomic_json(target, {"bot": bot, "revision": dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + name, "parameters": overrides})
            result["status"] = "applied"
    return result


def once(apply: bool) -> list[dict]:
    ledger = load_ledger(); results = []
    for run in sorted(RUNS.iterdir() if RUNS.exists() else []):
        if not run.is_dir() or run.name < MIN_RUN or not run.name.endswith(("-winner", "-apex")): continue
        results.append(inspect(run, ledger, apply))
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    for r in results:
        if apply and r["status"] not in ("not_ready", "not_finished", "already_processed"):
            ledger.setdefault("processed", {})[r["run"]] = {"status": r["status"], "time": now}
    atomic_json(LEDGER, ledger)
    journal = JOURNAL / "tune_live_after_game.jsonl"; JOURNAL.mkdir(parents=True, exist_ok=True)
    with journal.open("a", encoding="utf-8") as f:
        for r in results: f.write(json.dumps({"time": now, "apply": apply, **r}, sort_keys=True) + "\n")
    note = JOURNAL / ("tune_live_after_game_" + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d") + ".md")
    with note.open("a", encoding="utf-8") as f:
        for r in results:
            f.write(f"- {now} apply={apply} run={r.get('run')} status={r.get('status')}: {r.get('reason', '')}\n")
    return results


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--once", action="store_true"); ap.add_argument("--interval", type=int, default=30); ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    while True:
        print(json.dumps(once(a.apply), indent=2))
        if a.once: return
        time.sleep(max(1, a.interval))


if __name__ == "__main__": main()
