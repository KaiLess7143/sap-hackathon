#!/usr/bin/env python3
"""Local-only status monitor for the three real-server bot processes.

Reads supervisor output and run logs already written under ``runs/``. It makes no
network requests and never reads credentials or environment variables.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SUPERVISOR = ROOT / "runs/live-supervisor/20261206T043656Z"
MODELS = ("apex", "winner", "climber")
OUTPUT_JSON = ROOT / "svai/live_status.json"
OUTPUT_MD = ROOT / "svai/LIVE_STATUS.md"
SUPERVISOR_TAIL_LIMIT = 256 * 1024
RUN_TAIL_LIMIT = 4 * 1024 * 1024


class IncrementalReader:
    """Read appended lines by offset; on first use read only a bounded tail."""

    def __init__(self) -> None:
        self.offsets: dict[Path, int] = {}
        self.partials: dict[Path, str] = {}

    def lines(self, path: Path, initial_limit: int) -> list[str]:
        try:
            size = path.stat().st_size
        except OSError:
            self.offsets.pop(path, None)
            self.partials.pop(path, None)
            return []

        offset = self.offsets.get(path)
        partial = self.partials.get(path, "")
        if offset is None or size < offset:
            offset = max(0, size - initial_limit)
            partial = ""
            self.offsets[path] = offset
            self.partials[path] = ""

        try:
            with path.open("rb") as stream:
                stream.seek(offset)
                data = stream.read()
                self.offsets[path] = stream.tell()
        except OSError:
            return []

        text = partial + data.decode("utf-8", errors="replace")
        split = text.splitlines(keepends=True)
        complete: list[str] = []
        pending = ""
        for item in split:
            if item.endswith(("\n", "\r")):
                complete.append(item.rstrip("\r\n"))
            else:
                pending = item
        self.partials[path] = pending
        return complete


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def safe_relpath(value: str) -> Path | None:
    value = value.strip().strip("'\" ,)")
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    try:
        resolved = path.resolve()
        resolved.relative_to(ROOT.resolve())
    except (OSError, ValueError):
        return None
    return resolved


def parse_json_lines(lines: list[str]):
    for line in lines:
        try:
            yield json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue


def blank_bot(model: str) -> dict[str, Any]:
    return {
        "slot": model,
        "effective_model": model,
        "effective_agent": None,
        "parameter_revision": None,
        "team": None,
        "connectivity": "unknown",
        "last_connection_log": None,
        "server_phase": None,
        "phase": "UNKNOWN",
        "tick": None,
        "rank": None,
        "rank_tied": False,
        "score": None,
        "balance": None,
        "stores": [],
        "http_errors": 0,
        "last_http_error_status": None,
        "bot_errors": 0,
        "log_dir": None,
        "game_directory": None,
        "finished": False,
        "last_log_time": None,
    }


def load_supervisor_pids() -> dict[str, int]:
    try:
        payload = json.loads((SUPERVISOR / "processes.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    pids: dict[str, int] = {}
    for process in payload.get("processes", []):
        try:
            pids[str(process["bot"])] = int(process["pid"])
        except (KeyError, TypeError, ValueError):
            continue
    return pids


def pid_is_alive(pid: int | None) -> bool | None:
    if pid is None:
        return None
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def discover_supervisor(reader: IncrementalReader, status: dict[str, dict[str, Any]], pids: dict[str, int]) -> None:
    for model in MODELS:
        bot = status[model]
        path = SUPERVISOR / f"{model}.log"
        for line in reader.lines(path, SUPERVISOR_TAIL_LIMIT):
            team_match = re.search(r"this key is team:\s*(.+?)\s*$", line)
            if team_match:
                bot["team"] = team_match.group(1).strip()

            lower = line.lower()
            if "connected to the lobby stream" in lower:
                bot["last_connection_signal"] = "connected"
                bot["last_connection_log"] = line.strip()
            elif any(x in lower for x in ("stream closed", "disconnected", "stream error")):
                bot["last_connection_signal"] = "disconnected"
                bot["last_connection_log"] = line.strip()

            phase_match = re.search(r"game is in\s+([A-Z_]+)", line)
            if phase_match:
                bot["server_phase"] = phase_match.group(1)
            elif re.search(r"\bLOBBY:\s*waiting", line):
                bot["server_phase"] = "LOBBY"

            start_match = re.search(r"\bstart\b.*?\bdir=([^\s]+)", line)
            if start_match:
                run_dir = safe_relpath(start_match.group(1))
                if run_dir is not None:
                    if bot.get("log_dir") and str(run_dir) != bot["log_dir"]:
                        for field, value in (("phase", bot.get("server_phase") or "UNKNOWN"), ("tick", None), ("rank", None),
                                             ("score", None), ("balance", None), ("stores", []),
                                             ("heartbeat_utc", None)):
                            bot[field] = value
                    bot["log_dir"] = str(run_dir)
                    bot["last_log_time"] = utc_now()
        bot["supervisor_pid_alive"] = pid_is_alive(pids.get(model))
        signal = bot.get("last_connection_signal")
        if signal == "connected":
            connection = "last reported connected"
        elif signal == "disconnected":
            connection = "last reported disconnected"
        else:
            connection = "unknown"
        if bot["supervisor_pid_alive"] is True:
            connection += "; supervisor pid alive" if connection != "unknown" else "supervisor pid alive; connection unknown"
        elif bot["supervisor_pid_alive"] is False:
            connection += "; supervisor pid not running" if connection != "unknown" else "supervisor pid not running"
        bot["connectivity"] = connection


def process_run_logs(reader: IncrementalReader, bot: dict[str, Any], cache: dict[str, Any]) -> None:
    raw_dir = bot.get("log_dir")
    if not raw_dir:
        return
    run_dir = Path(raw_dir)
    if not run_dir.is_dir():
        return

    # The slot can intentionally run a different strategy via a per-game param snapshot.
    try:
        params = json.loads((run_dir / "parameters.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        params = None
    if isinstance(params, dict):
        bot_name = str(params.get("bot") or "")
        bot["effective_model"] = bot_name.split(":", 1)[-1] if bot_name else bot["slot"]
        bot["effective_agent"] = params.get("agent")
        bot["parameter_revision"] = params.get("revision")

    for row in parse_json_lines(reader.lines(run_dir / "events.jsonl", RUN_TAIL_LIMIT)):
        if row.get("kind") != "event":
            continue
        event_name = row.get("event")
        timestamp = int(row.get("ts") or 0)
        if event_name == "heartbeat":
            cache["heartbeat_utc"] = datetime.fromtimestamp(timestamp / 1000, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            cache["last_stream_event_ts"] = timestamp
            continue
        if event_name == "_connected":
            cache["stream_state"] = "connected"
            continue
        if event_name == "_disconnected":
            cache["stream_state"] = "disconnected"
            continue
        if event_name != "tick":
            continue
        payload = row.get("parsed")
        if not isinstance(payload, dict):
            continue
        latest_tick = cache.get("latest_tick")
        if latest_tick is None or timestamp >= latest_tick[0]:
            cache["latest_tick"] = (timestamp, payload)
        board = payload.get("leaderboard")
        if isinstance(board, list):
            cache["latest_board"] = board

    for row in parse_json_lines(reader.lines(run_dir / "decisions.jsonl", RUN_TAIL_LIMIT)):
        if row.get("kind") not in ("auction", "playing"):
            continue
        if not isinstance(row.get("obs"), dict):
            continue
        timestamp = int(row.get("ts") or 0)
        latest_decision = cache.get("latest_decision")
        if latest_decision is None or timestamp >= latest_decision[0]:
            cache["latest_decision"] = (timestamp, row)

    latest_tick = cache.get("latest_tick")
    latest_decision = cache.get("latest_decision")
    latest_board = cache.get("latest_board")
    progress_timestamp = 0
    if latest_tick:
        payload = latest_tick[1]
        bot["phase"] = payload.get("phase") or bot["phase"]
        bot["tick"] = payload.get("tick")
        progress_timestamp = latest_tick[0]
        board = payload.get("leaderboard")
        if isinstance(board, list):
            latest_board = board
        bot["last_log_time"] = utc_now()

    if latest_decision and latest_decision[0] >= progress_timestamp:
        row = latest_decision[1]
        obs = row["obs"]
        bot["phase"] = row.get("phase") or bot["phase"]
        bot["tick"] = row.get("tick", obs.get("tick"))
        bot["balance"] = obs.get("balance", bot["balance"])
        bot["stores"] = obs.get("stores", bot["stores"])
        progress_timestamp = latest_decision[0]
    elif latest_decision:
        obs = latest_decision[1]["obs"]
        bot["balance"] = obs.get("balance", bot["balance"])
        bot["stores"] = obs.get("stores", bot["stores"])
    if progress_timestamp:
        bot["last_log_time"] = datetime.fromtimestamp(progress_timestamp / 1000, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    bot["heartbeat_utc"] = cache.get("heartbeat_utc", bot.get("heartbeat_utc"))

    team = bot.get("team")
    if latest_board and team:
        own = next((row for row in latest_board if row.get("teamName") == team), None)
        if own is not None:
            own_score = own.get("score") or 0
            bot["rank"] = 1 + sum((row.get("score") or 0) > own_score for row in latest_board)
            bot["rank_tied"] = sum((row.get("score") or 0) == own_score for row in latest_board) > 1
            bot["score"] = own.get("score")
            if bot.get("balance") is None:
                bot["balance"] = own.get("balance")

    for row in parse_json_lines(reader.lines(run_dir / "http.jsonl", RUN_TAIL_LIMIT)):
        try:
            code = int(row.get("status"))
        except (TypeError, ValueError):
            continue
        if code >= 400:
            cache["http_errors"] = cache.get("http_errors", 0) + 1
            cache["last_http_error_status"] = code
    bot["http_errors"] = cache.get("http_errors", 0)
    bot["last_http_error_status"] = cache.get("last_http_error_status")

    # Keep diagnostic output non-sensitive: expose only the count, never log lines or payloads.
    error_path = run_dir / "errors.log"
    cache["bot_errors"] = cache.get("bot_errors", 0) + sum(
        1 for line in reader.lines(error_path, RUN_TAIL_LIMIT) if line.strip()
    )
    bot["bot_errors"] = cache["bot_errors"]
    bot["game_directory"] = str(run_dir)
    bot["finished"] = (run_dir / "summary.md").is_file() or bool(
        latest_tick and str(latest_tick[1].get("phase", "")).upper() == "FINISHED"
    )


def render_markdown(status: dict[str, Any]) -> str:
    lines = [
        "# Real-server bot status",
        "",
        f"Updated: `{status['updated_utc']}`  ",
        f"Source: local supervisor and run logs; interval `{status['interval_seconds']}s`; no network calls.",
        "",
        "| Slot | Effective model | Team | Connection | Phase | Tick | Rank | Score | Balance | Stores | Errors |",
        "|---|---|---|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for model in MODELS:
        bot = status["bots"][model]
        rank = f"{bot['rank']}{' (tie)' if bot['rank_tied'] else ''}" if bot["rank"] is not None else "—"
        score = f"{bot['score']:,}" if isinstance(bot["score"], (int, float)) else "—"
        balance = f"{bot['balance']:,}" if isinstance(bot["balance"], (int, float)) else "—"
        tick = f"{bot['tick']}" if bot["tick"] is not None else "—"
        stores = ", ".join(str(x) for x in bot["stores"]) or "—"
        errors = bot["http_errors"] + bot["bot_errors"]
        lines.append(
            f"| `{model}` | `{bot['effective_model']}` | {bot['team'] or '—'} | {bot['connectivity']} | {bot['phase']} | "
            f"{tick} | {rank} | {score} | {balance} | {stores} | {errors} "
            f"(HTTP {bot['http_errors']}, bot {bot['bot_errors']}) |"
        )
    lines.extend(["", "## Per-bot details", ""])
    for model in MODELS:
        bot = status["bots"][model]
        lines.append(f"### {model}")
        lines.append("")
        lines.append(f"- Team: {bot['team'] or 'unknown'}")
        lines.append(f"- Effective model: `{bot['effective_model']}` ({bot['effective_agent'] or 'agent unspecified'})")
        lines.append(f"- Parameter revision: {bot['parameter_revision'] or 'unspecified'}")
        lines.append(f"- Connectivity: {bot['connectivity']} ({bot['last_connection_log'] or 'no connection message yet'})")
        lines.append(f"- Latest SSE heartbeat: {bot['heartbeat_utc'] or 'none observed'}")
        lines.append(f"- Server phase: {bot['server_phase'] or 'unknown'}")
        lines.append(f"- Game finished: {'yes' if bot['finished'] else 'no'}")
        lines.append(f"- Game directory: `{bot['game_directory'] or 'none yet'}`")
        lines.append(f"- Latest HTTP error status: {bot['last_http_error_status'] or 'none'}")
        lines.append("")
    return "\n".join(lines)


def write_status(reader: IncrementalReader, interval: float, cache: dict[str, Any]) -> dict[str, Any]:
    bots = {model: blank_bot(model) for model in MODELS}
    supervisor_state = cache.setdefault("__supervisor__", {model: blank_bot(model) for model in MODELS})
    discover_supervisor(reader, supervisor_state, load_supervisor_pids())
    for model in MODELS:
        old_dir = cache.setdefault(model, {}).get("run_dir")
        source = supervisor_state[model]
        new_dir = source.get("log_dir")
        if new_dir and new_dir != old_dir:
            # A play_stay process may create one run directory per game.
            cache[model] = {"run_dir": new_dir}
        for field in ("team", "connectivity", "last_connection_log", "server_phase", "log_dir", "supervisor_pid_alive"):
            bots[model][field] = source.get(field)
        if new_dir:
            process_run_logs(reader, bots[model], cache[model])
            stream_state = cache[model].get("stream_state")
            if stream_state:
                bots[model]["connectivity"] += f"; SSE {stream_state}"
            elif bots[model].get("heartbeat_utc"):
                heartbeat = datetime.fromisoformat(bots[model]["heartbeat_utc"].replace("Z", "+00:00"))
                age = max(0, int((datetime.now(timezone.utc) - heartbeat).total_seconds()))
                freshness = "fresh" if age <= 60 else "stale"
                bots[model]["connectivity"] += f"; SSE heartbeat {freshness} ({age}s ago)"
        elif source.get("server_phase"):
            bots[model]["phase"] = source["server_phase"]
        if bots[model]["phase"] not in ("PLAYING", "FINISHED"):
            bots[model]["rank"] = None
            bots[model]["rank_tied"] = False
            bots[model]["score"] = None

    result = {
        "updated_utc": utc_now(),
        "interval_seconds": interval,
        "source": "local supervisor/run logs only",
        "bots": bots,
    }
    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    OUTPUT_MD.write_text(render_markdown(result) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="write one status snapshot and exit")
    parser.add_argument("--interval", type=float, default=30, help="poll interval in seconds (default: 30)")
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be positive")

    reader = IncrementalReader()
    cache: dict[str, dict[str, Any]] = {}
    while True:
        result = write_status(reader, args.interval, cache)
        print(f"{result['updated_utc']} wrote {OUTPUT_JSON.relative_to(ROOT)} and {OUTPUT_MD.relative_to(ROOT)}", flush=True)
        if args.once:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
