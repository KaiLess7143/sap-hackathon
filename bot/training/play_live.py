"""One-command launcher for a REAL game: full append-only logs around live.py / live_v6.py.

    python -m bot.training.play_live --bot rule:champion --server https://HOST --team "Team X" \
        --key TOKEN --playing-ticks 50 [--game ID] [--log-dir runs/live/<UTC>-champion]

Rule bots never import torch (live_v6 loads it lazily for moe:/expert: only). Standard library only.
Log dir (append-only, one flush per line, the API key replaced by REDACTED everywhere):
  http.jsonl       every request (method, path, body) and response (status, body, latency ms)
  events.jsonl     every SSE event raw + parsed, stream opens/closes/errors
  decisions.jsonl  every bot decision: tick, phase, observation, action, reason, compute ms, deadline margin
  errors.log       every exception with traceback
  summary.md       written at the end (also on SIGINT/SIGTERM or a crash)
`--game` is only recorded: the server has one live game and /stream follows it.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import signal
import sys
import threading
import time
import traceback
import urllib.request
from datetime import datetime, timezone

from .interface import RivalMemory
from .live import Client, LiveEngine, now_ms
from .simulator.engine import AUCTION, FINISHED, PLAYING

STREAM_RETRY_S = 6.0  # reopens are capped at 12/min per team


class Logs:
    """Four append-only files; every line is flushed and scrubbed of the secrets."""

    def __init__(self, directory: str, secrets: list[str]):
        os.makedirs(directory, exist_ok=True)
        self.dir, self.secrets, self.lock = directory, [s for s in secrets if s], threading.Lock()
        self.files = {n: open(os.path.join(directory, n), "a", encoding="utf-8")
                      for n in ("http.jsonl", "events.jsonl", "decisions.jsonl", "errors.log")}

    def scrub(self, text: str) -> str:
        for s in self.secrets:
            text = text.replace(s, "REDACTED")
        return text

    def write(self, name: str, text: str) -> None:
        with self.lock:
            f = self.files[name]
            f.write(self.scrub(text) + "\n")
            f.flush()

    def rec(self, name: str, **fields) -> None:
        self.write(name, json.dumps({"ts": now_ms(), **fields}, default=repr))

    def error(self, where: str, exc: BaseException | None = None) -> None:
        tb = "".join(traceback.format_exception(exc)) if exc else ""
        self.write("errors.log", f"{time.strftime('%H:%M:%S')} {where}\n{tb}")
        self.say(f"ERROR {where}: {exc!r}")

    def say(self, msg: str) -> None:
        print(self.scrub(f"LIVE {time.strftime('%H:%M:%S')} {msg}"), flush=True)

    def close(self) -> None:
        for f in self.files.values():
            f.close()


class LoggingClient(Client):
    """live.Client that logs every request/response and every SSE event."""

    def __init__(self, base_url: str, api_key: str, logs: Logs):
        super().__init__(base_url, api_key=api_key)
        self.logs, self.writes, self.http_ms, self.n_req = logs, [], 0.0, 0
        self.status_counts: dict[str, int] = {}

    def _send(self, method, path, body):  # overridden by the test's fake server
        return Client.request(self, method, path, body)

    def request(self, method, path, body=None):
        t = time.perf_counter()
        try:
            status, reply = self._send(method, path, body)
        except Exception as exc:  # noqa: BLE001 - a network failure is a failed action, not a crash
            status, reply = 0, {"error": repr(exc)}
        ms = (time.perf_counter() - t) * 1000
        self.http_ms += ms
        self.n_req += 1
        key = f"{method} {status}"
        self.status_counts[key] = self.status_counts.get(key, 0) + 1
        if method != "GET":
            self.writes.append((method, path, body, status))
        self.logs.rec("http.jsonl", method=method, path=path, body=body, status=status, reply=reply,
                      ms=round(ms, 1))
        return status, reply

    def _open(self):  # overridden by the test's fake server
        req = urllib.request.Request(self.base + "/stream", headers=self.headers)
        return urllib.request.urlopen(req, timeout=60)

    def stream(self, out: queue.Queue, stop: threading.Event) -> None:
        log = self.logs
        while not stop.is_set():
            resp = None
            try:
                resp = self._open()
                log.rec("events.jsonl", kind="open")
                out.put(("_connected", None))
                event, data = None, []
                for raw in resp:
                    if stop.is_set():
                        return
                    line = raw.decode().rstrip("\r\n")
                    if line.startswith(":") or (not line and not event):
                        log.rec("events.jsonl", kind="heartbeat", raw=line)
                    elif line.startswith("event:"):
                        event = line[6:].strip()
                    elif line.startswith("data:"):
                        data.append(line[5:])
                    elif not line:
                        text = "".join(data)
                        try:
                            parsed = json.loads(text) if text else None
                            log.rec("events.jsonl", kind="event", event=event, raw=text, parsed=parsed)
                            out.put((event, parsed))
                        except ValueError as exc:
                            log.rec("events.jsonl", kind="parse_error", event=event, raw=text, error=repr(exc))
                        event, data = None, []
                log.rec("events.jsonl", kind="closed")
                out.put(("_disconnected", "stream closed"))
            except Exception as exc:  # noqa: BLE001 - any failure means reconnect
                log.rec("events.jsonl", kind="stream_error", error=repr(exc))
                out.put(("_disconnected", repr(exc)))
            finally:
                getattr(resp, "close", lambda: None)()
            stop.wait(STREAM_RETRY_S if self.retry_s is None else self.retry_s)

    retry_s = None  # the test sets a short value


def observation(engine) -> dict:
    t = engine.teams[engine.team_id]
    return {"tick": engine.tick, "phase": engine.phase, "balance": t.balance,
            "stores": sorted(t.owned_stores), "contracts": len(t.contracts),
            "open_rounds": [(r.id, r.high_bid.amount if r.high_bid else None) for r in engine.open_rounds],
            "net_worth": engine.net_worth(engine.team_id)}


def summarize(args, logs, client, bot, engine, counts, board, outcome, started) -> str:
    rank = score = None
    if board and engine is not None:
        ordered = sorted(board, key=lambda r: -r["score"])
        for i, row in enumerate(ordered, 1):
            if row["teamName"] == engine.me:
                rank, score = i, row["score"]
    lines = [f"# Live game summary", "",
             f"- outcome: {outcome}", f"- bot: {args.bot}  team: {args.team}  game: {args.game}  server: {args.server}",
             f"- wall time: {time.time() - started:.0f} s",
             f"- final score: {score}  rank: {rank} of {len(board or [])}",
             f"- decisions: {counts['decisions']}  bids sent: {counts['bids']}  loop errors: {counts['errors']}",
             f"- fallback: {(getattr(bot, 'fallback_reason', None) if bot else None) or 'no'}",
             f"- http requests: {client.n_req}, total {client.http_ms:.0f} ms; by status: {client.status_counts}"]
    if bot is not None and hasattr(bot, "summary"):
        lines.append(f"- timing: {bot.summary()}")
    if board:
        lines += ["", "## Final leaderboard", "```", json.dumps(board, indent=1), "```"]
    return logs.scrub("\n".join(lines) + "\n")


class GameWatch:
    """Spots a server restart / new game inside a running process (state would be stale)."""

    def __init__(self, state: dict | None = None):
        self.ident = self._ident(state)
        self.max_tick, self.seen_playing = -1, False

    @staticmethod
    def _ident(state):
        return (state.get("gameName"), state.get("mapId")) if state else None

    def check(self, phase, tick, state=None, auction_open=False) -> str | None:
        new = self._ident(state)
        if self.ident and new and new != self.ident:
            return f"game identity changed {self.ident} -> {new}"
        if phase == PLAYING:
            self.seen_playing = True
        elif self.seen_playing and (phase in ("LOBBY", AUCTION) or auction_open) and phase != FINISHED:
            return f"phase {phase} after PLAYING"
        if tick is not None:
            # A reconnect can replay a slightly older tick; only a big drop means a new game.
            if tick < self.max_tick - 20:
                return f"tick went backwards {self.max_tick} -> {tick}"
            self.max_tick = max(self.max_tick, tick)
        return None


def run(args, client_cls=LoggingClient) -> int:
    from .live import make_bot  # lazy: keeps `import play_live` cheap; torch only for moe:/expert:
    from .live_v6 import call_prepare, configure_open_bidding
    key = args.key or os.environ.get("SPICERUSH_API_KEY")
    if not key:
        raise SystemExit("pass --key or set SPICERUSH_API_KEY")
    logs = Logs(args.log_dir, [key])
    started, outcome, board = time.time(), "running", None
    client = client_cls(args.server, key, logs)
    counts = {"decisions": 0, "bids": 0, "errors": 0}
    stop, events = threading.Event(), queue.Queue()
    engine = bot = None
    quit_flag = threading.Event()
    old = {}

    def on_signal(signum, _frame):
        quit_flag.set()
        logs.say(f"signal {signum}: stopping")
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            old[sig] = signal.signal(sig, on_signal)
        except ValueError:  # not the main thread
            pass
    logs.rec("events.jsonl", kind="start", args={**vars(args), "key": "REDACTED"})
    logs.say(f"start bot={args.bot} team={args.team} server={args.server} game={args.game} dir={args.log_dir}")
    try:
        threading.Thread(target=client.stream, args=(events, stop), daemon=True).start()
        for attempt in range(1, 400):  # the game may not be published yet
            if quit_flag.is_set():
                raise KeyboardInterrupt
            try:
                engine = LiveEngine(client, args.playing_ticks, args.max_contract_fraction,
                                    log=lambda m: logs.say(m))
                break
            except Exception as exc:  # noqa: BLE001
                logs.error(f"engine init attempt {attempt}", exc)
                quit_flag.wait(3)
        else:
            raise RuntimeError("could not initialise the engine")
        if args.team and engine.me != args.team:
            logs.error(f"team mismatch: server says {engine.me!r}, --team is {args.team!r}")
        from .live_params import resolve_live_assignment
        args.bot, assignment_file = resolve_live_assignment(args.bot, engine.me, logs)
        if assignment_file:
            args.params_file = assignment_file
        if args.bot == "orchestrator":
            from .orchestrator.bot import OrchestratorBot
            bot = OrchestratorBot(engine.team_id, args.memory, args.mode)
        else:
            bot = make_bot(args.bot, engine.team_id, None, engine.map, args.fallback, log=lambda m: logs.say(m))
        from .live_params import apply_live_params
        apply_live_params(bot, args.bot, getattr(args, "params_file", None), logs)
        if hasattr(bot, "prepare"):
            try:
                call_prepare(bot, engine, client)
            except Exception as exc:  # noqa: BLE001
                logs.error("prepare (capacity/RTT)", exc)
        memory = RivalMemory.load(os.path.join(args.log_dir, "rival_memory.json"))
        bot.rival_memory = memory
        bot.rival_names = {i: n for n, i in engine.team_index.items()}
        no_snipe, avoid_names = getattr(args, "no_snipe", False), getattr(args, "avoid_teams", "")
        avoid = {engine.team_index[n.strip()] for n in avoid_names.split(",") if n.strip() in engine.team_index} - {engine.team_id}
        # Always configure custom rule bots. Winner/Diana use this hook to
        # activate their live auction windows even when no optional CLI flags
        # were supplied. For ordinary bots, no_snipe=False is a no-op.
        configure_open_bidding(bot, no_snipe, avoid)
        logs.say(f"open bidding no_snipe={no_snipe} avoid={sorted(avoid)}")
        engine.ensure_shield_prices()
        logs.say(f"team={engine.me} phase={engine.phase} teams={engine.team_index}")
        try:
            watch = GameWatch(client.get("/game/state"))
        except Exception as exc:  # noqa: BLE001
            logs.error("game identity", exc)
            watch = GameWatch()
        restart = []

        def decide(kind, fn):
            """Run one bot decision with an observation / timing record; never raises."""
            obs, w0, h0, t0 = observation(engine), len(client.writes), client.http_ms, time.perf_counter()
            action, margin = None, None
            try:
                action, margin = fn()
            except Exception as exc:  # noqa: BLE001 - keep the game going, skip this action
                counts["errors"] += 1
                logs.error(f"{kind} decision tick={engine.tick}", exc)
            ms = (time.perf_counter() - t0) * 1000
            counts["decisions"] += 1
            sent = [list(w) for w in client.writes[w0:]]
            logs.rec("decisions.jsonl", kind=kind, tick=engine.tick, phase=engine.phase, obs=obs, action=action,
                     sent=sent, agent="fallback" if getattr(bot, "fallback_reason", None) else "primary",
                     reason=getattr(bot, "fallback_reason", None), total_ms=round(ms, 1),
                     compute_ms=round(ms - (client.http_ms - h0), 1), deadline_margin_ms=margin)
            logs.say(f"{kind} tick={engine.tick} action={action} sent={len(sent)} {ms:.0f} ms")

        def auction_step():
            sid, amount = bot.decide_auction(engine)
            r = engine.round_for_store(sid)
            if r is None or amount is None or engine.now_ms >= r.ends_at_ms:
                return {"store": sid, "amount": amount, "round": getattr(r, "id", None), "sent": False}, None
            margin = r.ends_at_ms - now_ms() - getattr(bot, "delta_ms", 0)
            ok = engine.submit_bid(engine.team_id, r.id, amount)
            counts["bids"] += 1
            return {"store": sid, "amount": amount, "round": r.id, "ok": ok}, round(margin)

        def playing_step():
            engine.sync_suppliers()
            engine.public_memory.observe_tick(engine.teams, engine.map.suppliers, engine.supplier_used_capacity)
            bot.act_playing(engine)
            return None, None  # the actions are the writes recorded in `sent`

        acted_tick = -1
        restart_exit = False
        while engine.phase != FINISHED and not quit_flag.is_set():
            try:
                event, data = events.get(timeout=bot.wake_in(engine) if hasattr(bot, "wake_in") else 0.2)
            except queue.Empty:
                event, data = None, None
            batch = [(event, data)]
            while engine.phase == AUCTION:  # freshest high bid: apply every queued SSE event before deciding
                try:
                    batch.append(events.get_nowait())
                except queue.Empty:
                    break
            saw_contracts = any(e == "contracts" for e, _ in batch)
            for event, data in batch:
                try:
                    if event == "_connected":
                        st = client.get("/game/state")
                        why = watch.check(st["phase"], int(st["tick"]), st)
                        if why:
                            restart.append(why)
                        engine.sync_state(st)
                        engine.ensure_shield_prices()
                    elif event == "_disconnected":
                        logs.say(f"stream lost: {data}")
                    elif event == "auction":
                        if data and data.get("status") == "OPEN" and watch.seen_playing:
                            restart.append("auction round OPEN after PLAYING")
                        if engine.on_auction(data):
                            engine.sync_state()
                            engine.ensure_shield_prices()
                    elif event == "tick":
                        engine.on_tick(data)
                        if engine.phase == PLAYING and acted_tick < 0:
                            engine.sync_state()
                            engine.ensure_shield_prices()
                    elif event == "zone-stats":
                        engine.on_zone_stats(data)
                    elif event == "market":
                        engine.on_market(data)
                    elif event == "contracts":
                        engine.on_contracts(data)
                except Exception as exc:  # noqa: BLE001
                    counts["errors"] += 1
                    logs.error(f"event {event}", exc)
            engine.now_ms = now_ms()
            if getattr(engine, "map_mismatch", False) and not restart:
                restart.append("stores not on the loaded map (map changed)")
            why = watch.check(engine.phase, engine.tick) if not restart else restart[0]
            if why:
                logs.say(f"NEW GAME detected ({why}): exiting for a fresh process")
                outcome = f"restart needed: {why}"
                restart_exit = True
                break
            if engine.phase == AUCTION and engine.open_rounds:
                last = engine._last_bid_attempt.get(engine.team_id, 0)  # noqa: SLF001
                if (bot.auction_due(engine) if hasattr(bot, "auction_due")
                        else engine.now_ms - last >= engine.rules.auction_bid_cooldown_ms):
                    decide("auction", auction_step)
            # `contracts` is the last event of a tick: the mirror is complete.
            elif engine.phase == PLAYING and saw_contracts and engine.tick > acted_tick:
                acted_tick = engine.tick
                decide("playing", playing_step)
        if not restart_exit:
            outcome = "finished" if engine.phase == FINISHED else "interrupted by signal"
    except KeyboardInterrupt:
        outcome = "interrupted before the game started"
    except BaseException as exc:  # noqa: BLE001 - always leave a summary
        counts["errors"] += 1
        outcome = f"crashed: {exc!r}"
        logs.error("run", exc)
    finally:
        stop.set()
        try:
            board = client.get("/leaderboard")
            if engine is not None and engine.phase == FINISHED and bot is not None:
                rivals = {i: n for i, n in bot.rival_names.items() if i != engine.team_id}
                scores = {engine.team_index[r["teamName"]]: r["score"] for r in board if r["teamName"] in engine.team_index}
                memory.record_game(engine, rivals, {i: scores.get(i, 0) for i in rivals})
                if hasattr(bot, "on_game_end"):
                    bot.on_game_end(engine, board, "live", args.game)
                memory.save(os.path.join(args.log_dir, "rival_memory.json"))
        except Exception as exc:  # noqa: BLE001
            logs.error("final leaderboard", exc)
        try:
            text = summarize(args, logs, client, bot, engine, counts, board, outcome, started)
            with open(os.path.join(args.log_dir, "summary.md"), "w", encoding="utf-8") as f:
                f.write(text)
            logs.say(f"done outcome={outcome} decisions={counts['decisions']} errors={counts['errors']} "
                     f"summary={os.path.join(args.log_dir, 'summary.md')}")
        finally:
            logs.close()
            for sig, handler in old.items():
                signal.signal(sig, handler)
    return 0 if outcome == "finished" else 3 if outcome.startswith("restart needed") else 1


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bot", default="rule:champion", help="rule:<style> (no torch), moe:<ckpt>, expert:<ckpt>")
    p.add_argument("--server", required=True, help="base URL of the game server")
    p.add_argument("--team", default="", help="team name; only checked against /teams/me")
    p.add_argument("--params-file", help="validated auction parameters; read once before each game")
    p.add_argument("--key", help="API key (or env SPICERUSH_API_KEY)")
    p.add_argument("--game", default="", help="game id; recorded in the logs only")
    p.add_argument("--memory", default="runs/orchestrator_memory.json", help="orchestrator memory JSON")
    p.add_argument("--mode", choices=("final", "practice"), default="final", help="orchestrator: exploit only, or explore")
    p.add_argument("--playing-ticks", type=int, required=True, help="the organizer's playingTicks")
    p.add_argument("--max-contract-fraction", type=float, default=0.1)
    p.add_argument("--fallback", default=None, help="v6 bots: fallback agent (default champion)")
    p.add_argument("--no-snipe", action="store_true",
                   help="rule bots: bid openly from the round start, answer every outbid, never above their own cap")
    p.add_argument("--avoid-teams", default="", help="comma-separated team names; never outbid a round they lead")
    p.add_argument("--log-dir", help="default runs/live/<UTC timestamp>-<bot>")
    args = p.parse_args(argv)
    args.log_dir = args.log_dir or os.path.join(
        "runs", "live", f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{args.bot.rpartition(':')[2]}")
    sys.exit(run(args))


if __name__ == "__main__":
    main()
