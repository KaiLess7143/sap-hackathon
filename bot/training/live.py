"""Run a simulator bot against a real SpiceRush server over HTTP/SSE.

`LiveEngine` is a `simulator.Engine` mirrored from the server: the same bot
objects used in training (StrongBot, every rival style, ExpertBot, PolicyBot)
read it unchanged, and its action methods send REST requests instead of
changing state locally. Nothing here touches the Go bot in `bot/cmd/bot`.

One team:
    python -m bot.training.live play --api-key KEY --bot strong --playing-ticks 50
Local match (organizer secret, one process per team, prints the leaderboard):
    python -m bot.training.live match --bots strong,price_cutter,high_bidder,policy \
        --checkpoint bot/training/checkpoints/expert_pretrain_v2.pt --playing-ticks 50

The server does not publish playingTicks or maxContractDurationFraction; pass
the organizer's values (manual: "obtain other game settings from the organizers").
"""
from __future__ import annotations

import re
import argparse
from dataclasses import asdict
import json
import math
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from .simulator.auction import AuctionRound, Bid
from .interface import RivalMemory
from .simulator.engine import AUCTION, FINISHED, PLAYING, Contract, Engine
from .simulator.map_loader import load_map, load_runtime_map
from .simulator.rules import GameRules

PROVISIONAL_ID = 10 ** 12  # local ids for contracts the server has not reported yet


def now_ms() -> int:
    return int(time.time() * 1000)


class Client:
    def __init__(self, base_url: str, api_key: str | None = None, admin_secret: str | None = None):
        self.base = base_url.rstrip("/")
        self._rest = None
        if os.environ.get("SPICERUSH_REUSE_HTTP") == "1":
            from .http_transport import PersistentRest
            self._rest = PersistentRest(self.base)
        # Cloudflare in front of the hackathon server rejects the default Python-urllib agent (403, error 1010).
        self.headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) spicerush-bot/1.0", "Accept": "*/*"}
        if api_key:
            self.headers["X-Api-Key"] = api_key
        if admin_secret:
            self.headers["X-Admin-Secret"] = admin_secret

    def request(self, method: str, path: str, body=None) -> tuple[int, object]:
        if self._rest is not None:
            return self._rest.request(method, path, body, {**self.headers, "Content-Type": "application/json"})
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={**self.headers, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
                return resp.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as err:
            raw = err.read()
            try:
                return err.code, json.loads(raw) if raw else None
            except ValueError:
                return err.code, raw.decode(errors="replace")

    def get(self, path: str):
        status, body = self.request("GET", path)
        if status != 200:
            raise RuntimeError(f"GET {path} -> {status}: {body}")
        return body

    def stream(self, out: queue.Queue, stop: threading.Event) -> None:
        """Reader thread: puts (event, data) on `out`; reconnects with backoff."""
        delay = 1.0
        while not stop.is_set():
            try:
                req = urllib.request.Request(self.base + "/stream", headers=self.headers)
                with urllib.request.urlopen(req, timeout=60) as resp:
                    delay = 1.0
                    out.put(("_connected", None))
                    event, data = None, []
                    for raw in resp:
                        if stop.is_set():
                            return
                        line = raw.decode().rstrip("\r\n")
                        if line.startswith("event:"):
                            event = line[6:].strip()
                        elif line.startswith("data:"):
                            data.append(line[5:])
                        elif not line and event:
                            out.put((event, json.loads("".join(data)) if data else None))
                            event, data = None, []
            except Exception as exc:  # noqa: BLE001 - any stream failure means reconnect
                out.put(("_disconnected", repr(exc)))
            # Reopens are capped at 12/min per team; 5 s between attempts stays inside it.
            stop.wait(delay)
            delay = min(delay * 2, 5.0)


class LiveEngine(Engine):
    """Engine state mirrored from server reads and SSE events; actions go over REST."""

    def __init__(self, client: Client, playing_ticks: int, max_contract_fraction: float, log=print):
        self.client, self.log = client, log
        state = client.get("/game/state")
        snapshot = {"state": state, "suppliers": client.get("/suppliers"),
                    "stores": [client.get(f"/stores/{s['id']}") for s in state["stores"]]}
        game_map = load_runtime_map(snapshot)
        settings = state["auctionSettings"]
        rules = GameRules(auction_round_duration_ms=int(settings["roundDurationSeconds"]) * 1000,
                          auction_poll_interval_ms=int(settings["pollIntervalMs"]),
                          auction_bid_cooldown_ms=int(settings["bidCooldownMs"]),
                          auction_max_stores_per_team=int(settings["maxStoresPerTeam"]),
                          auction_min_bid=int(settings["minBid"]),
                          auction_max_bid=int(settings["maxBid"]),
                          max_contract_duration_fraction=max_contract_fraction)
        self.me = client.get("/teams/me")["teamName"]
        rivals = sorted(name for name in state["teamDisplayNames"] if name != self.me)
        self.team_index = {name: i for i, name in enumerate([self.me] + rivals)}
        super().__init__(game_map, list(self.team_index.values()),
                         starting_balance=int(settings["startingBalance"]),
                         playing_ticks=playing_ticks, rules=rules)
        self.team_id = 0
        self.store_index = {s.source_id: s.id for s in game_map.stores}
        self.store_by_name = {s.name: s.id for s in game_map.stores}
        self.supplier_index = {s.source_id: s.id for s in game_map.suppliers}
        # Engine.__init__ opened a simulated first round; the server's rounds replace it.
        self.auction_rounds, self._auction_index = {}, 0
        self.scores: dict[int, int] = {}
        self._next_contract_id = PROVISIONAL_ID
        self.phase = state["phase"]
        self.sync_state(state)

    # ------------------------------------------------------------ server -> mirror

    @staticmethod
    def _lookup_id(index: dict[int, int], raw_id) -> int | None:
        if raw_id is None:
            return None
        if raw_id in index:
            return index[raw_id]
        try:
            return index.get(int(raw_id))
        except (TypeError, ValueError):
            return None

    def sync_state(self, state=None) -> None:
        state = state or self.client.get("/game/state")
        self.phase, self.tick = state["phase"], int(state["tick"])
        self.now_ms = now_ms()
        for team in self.teams.values():
            team.owned_stores = set()
        unknown_stores = []
        for s in state.get("stores") or []:
            raw_id = s.get("id")
            sid = self._lookup_id(self.store_index, raw_id)
            if sid is None:
                unknown_stores.append(raw_id)
                continue
            self.store_rating[sid] = float(s["rating"])
            raw_owner = s.get("owner")
            owner = self.team_index.get(raw_owner) if raw_owner else None
            self.store_owner[sid] = -1 if owner is None else owner
            if owner is not None:
                self.teams[owner].owned_stores.add(sid)
            for p in s.get("pricing") or []:
                if p["productCategory"] == "PRODUCE":
                    self.store_price[sid] = int(p["price"])
        if unknown_stores and self.phase != FINISHED:
            self.log(f"warning: sync_state skipped unknown storeIds={unknown_stores}")
            self.map_mismatch = True
        if self.phase in (AUCTION, PLAYING):
            self.teams[self.team_id].balance = int(self.client.get("/teams/me")["balance"])

    def sync_suppliers(self) -> None:
        for s in self.client.get("/suppliers") or []:
            sup_id = self._lookup_id(self.supplier_index, s.get("id"))
            if sup_id is None:
                continue
            self.supplier_used_capacity[sup_id] = int(s["usedCapacity"])

    def on_auction(self, ev: dict) -> bool:
        """Returns True when a round closed (ownership changed)."""
        if not ev:
            return False
        self.now_ms = now_ms()
        rid = int(ev["roundId"])
        r = self.auction_rounds.get(rid)
        if r is None:
            sid = self._lookup_id(self.store_index, ev.get("storeId"))
            if sid is None and ev.get("storeId") is None and ev.get("storeName") is not None:
                sid = self.store_by_name.get(ev["storeName"])
            if sid is None:
                # A round for a store the loaded map lacks: the game started on another map.
                self.map_mismatch = True
                return False
            r = self.auction_rounds[rid] = AuctionRound(rid, sid, int(ev["endsAtEpochMs"]))
        leader = ev.get("currentLeader")
        if leader and ev.get("currentHighBid"):
            amount = int(ev["currentHighBid"])
            # a leader missing from the lobby roster (joined late, renamed) must not break the auction mirror
            if leader in self.team_index and (not r.bids or amount > r.bids[-1].amount):
                r.bids.append(Bid(self.team_index[leader], amount, self.now_ms))
        status = ev.get("status")
        if status == "OPEN" and self.phase not in (AUCTION, PLAYING, FINISHED):
            self.phase = AUCTION  # lobby -> auction; no tick event marks it
        self.public_memory.observe_auction_poll(self.open_rounds)
        closed = status != "OPEN" and r.status == "OPEN"
        if closed:
            if leader and ev.get("currentHighBid") and leader in self.team_index:
                tid = self.team_index[leader]
                win_amount = int(ev["currentHighBid"])
                r.winner = (tid, win_amount)
                if tid != self.team_id:
                    self.teams[tid].balance -= win_amount  # tick events during auction don't update balances mid-round
            r.win_outcome = ev.get("winOutcome")
        r.status = "OPEN" if status == "OPEN" else "CLOSED"
        self._auction_index = sum(x.status == "CLOSED" for x in self.auction_rounds.values())
        return closed

    def on_tick(self, ev: dict) -> None:
        self.phase, self.tick = ev["phase"], int(ev["tick"])
        for row in ev.get("leaderboard") or []:
            t = self.team_index.get(row["teamName"])
            if t is None:
                continue
            if self.phase in (AUCTION, PLAYING, FINISHED):  # the lobby board shows balance 0: keep the starting balance
                self.teams[t].balance = int(row["balance"])
            self.teams[t].total_revenue = int(row["totalRevenue"])
            self.scores[t] = int(row["score"])
            self.teams[t].disqualified = row.get("classificationStatus") == "DSQ"

    def on_zone_stats(self, ev: dict) -> None:
        for z in (ev or {}).get("zones") or []:
            for s in z.get("stores") or []:
                sid = self._lookup_id(self.store_index, s.get("storeId"))
                if sid is None and s.get("storeId") is None and s.get("storeName") in self.store_by_name:
                    sid = self.store_by_name[s["storeName"]]
                if sid is not None and s.get("rating") is not None:
                    self.store_rating[sid] = float(s["rating"])

    def ensure_shield_prices(self) -> None:
        """Set ceil(R) on owned empty unpriced stores before tick 1 runs."""
        if self.phase not in (AUCTION, PLAYING):
            return
        shield = int(math.ceil(self._reservation_price))
        for sid in sorted(self.teams[self.team_id].owned_stores):
            if self.store_price[sid] == 0 and self.store_stock[sid] == 0:
                self.set_price(self.team_id, sid, shield)

    def on_market(self, ev: dict) -> None:
        for s in (ev or {}).get("stores") or []:
            sid = self._lookup_id(self.store_index, s.get("storeId"))
            if sid is None:
                continue
            self.store_rating[sid] = float(s["rating"])
            self.store_stock[sid] = sum(int(i["quantity"]) for i in s.get("inventory") or []
                                        if i["productCategory"] == "PRODUCE")

    def on_contracts(self, ev: dict) -> None:
        team = self.teams[self.team_id]
        team.contracts = {}
        for c in (ev or {}).get("contracts") or []:
            sup_id = self._lookup_id(self.supplier_index, c.get("supplierId"))
            store_id = self._lookup_id(self.store_index, c.get("storeId"))
            if sup_id is None or store_id is None:
                continue
            team.contracts[int(c["contractId"])] = Contract(
                id=int(c["contractId"]), team_id=self.team_id,
                supplier_id=sup_id, store_id=store_id,
                quantity_per_tick=int(c["quantityPerTick"]), offered_price=int(c["offeredPrice"]),
                duration_ticks=int(c["durationTicks"]),
                submitted_tick=int(c["endTick"]) - int(c["durationTicks"]),
                status=c["status"], start_tick=c["startTick"], end_tick=int(c["endTick"]))

    # ------------------------------------------------------------ mirror -> server

    def submit_bid(self, team_id, round_id, amount):
        if team_id != self.team_id or amount is None:
            return False
        self._last_bid_attempt[team_id] = now_ms()
        status, body = self.client.request("POST", "/auction/bid", {"roundId": round_id, "amount": int(amount)})
        self.log(f"bid round={round_id} amount={amount} -> {status} {body or ''}")
        if status == 200 and round_id in self.auction_rounds:  # the confirming SSE event can lag one poll
            self.auction_rounds[round_id].bids.append(Bid(team_id, int(amount), now_ms()))
        if status == 400 and isinstance(body, dict) and round_id in self.auction_rounds:
            # "Bid must exceed current high bid of N": learn the true high bid from the reply, not stale SSE
            m = re.search(r"current high bid of (\d+)", str(body.get("error", "")))
            r = self.auction_rounds[round_id]
            if m and (not r.bids or int(m.group(1)) > r.bids[-1].amount):
                r.bids.append(Bid(-1, int(m.group(1)), now_ms()))
        if status == 429 and isinstance(body, dict) and body.get("retryAfterMs"):
            self._last_bid_attempt[team_id] = now_ms() + int(body["retryAfterMs"]) - self.rules.auction_bid_cooldown_ms
        return status == 200

    def set_price(self, team_id, store_id, price):
        if team_id != self.team_id or self.store_price[store_id] == price:
            return self.store_price[store_id] == price
        status, body = self.client.request("PUT", f"/stores/{self.map.stores[store_id].source_id}/pricing",
                                           {"productCategory": "PRODUCE", "qualityTier": "STANDARD",
                                            "price": int(price)})
        self.log(f"tick={self.tick} price store={self.map.stores[store_id].name} {price} -> {status} {body or ''}")
        if status == 200:
            self.store_price[store_id] = price
        return status == 200

    def sign_contract(self, team_id, store_id, supplier_id, quantity_per_tick, offered_price, duration_ticks):
        # Engine's checks reject what the server would reject, and record a provisional
        # contract so the bot sees it until the next `contracts` event replaces it.
        cid = super().sign_contract(team_id, store_id, supplier_id, quantity_per_tick, offered_price, duration_ticks)
        if cid is None or team_id != self.team_id:
            return None
        body = {"supplierId": self.map.suppliers[supplier_id].source_id,
                "storeId": self.map.stores[store_id].source_id, "quantityPerTick": quantity_per_tick,
                "offeredPrice": offered_price, "durationTicks": duration_ticks}
        status, reply = self.client.request("POST", "/contracts", body)
        self.log(f"tick={self.tick} contract {body} -> {status} {reply or ''}")
        if status != 200:
            team = self.teams[team_id]
            team.balance += team.contracts.pop(cid).original_cost
            return None
        return cid

    def cancel_contract(self, team_id, contract_id):
        if team_id != self.team_id or contract_id >= PROVISIONAL_ID:
            return None
        status, body = self.client.request("DELETE", f"/contracts/{contract_id}")
        self.log(f"tick={self.tick} cancel {contract_id} -> {status} {body or ''}")
        return super().cancel_contract(team_id, contract_id) if status == 200 else None

    def net_worth(self, team_id):
        return self.scores.get(team_id, super().net_worth(team_id))

    def step_tick(self):
        raise RuntimeError("the server advances ticks")

    def advance_auction(self, elapsed_ms):
        raise RuntimeError("the server runs the auction")


def same_map_shape(game_map) -> dict:
    """Map content without server ids or zone listing order, which differ between
    the YAML map and the server's runtime map of the same game."""
    d = asdict(game_map)
    for items in d.values():
        for x in items:
            x["source_id"] = None
            for key in ("store_ids", "zone_ids"):
                if key in x:
                    x[key] = sorted(x[key])
    return d


def make_bot(name: str, team_id: int, checkpoint: str | None, game_map, fallback: str | None = None, log=print):
    if name.partition(":")[0] in ("moe", "moe-rule", "expert", "rule") and ":" in name:
        from . import live_v6  # v6 interface agents: checkpoint in the spec, rule-bot fallback
        return live_v6.build_bot(name, team_id, fallback or live_v6.DEFAULT_FALLBACK, log=log)
    if name == "policy":
        import torch  # only the policy needs torch
        from .checkpoint import validate_checkpoint
        from .compare import PolicyBot
        from .env import ActionSpaceSizes
        from .policy import SpiceRushPolicy
        if not checkpoint:
            raise SystemExit("--bot policy needs --checkpoint")
        device = "cuda" if torch.cuda.is_available() else "cpu"
        state = torch.load(checkpoint, map_location=device)
        sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
        validate_checkpoint(state, sizes=sizes)
        trained = load_map(state["config"]["game"].get("map_path"))
        validate_checkpoint(state, game_map=trained)
        if same_map_shape(trained) != same_map_shape(game_map):
            raise SystemExit("server map differs from the checkpoint's training map; retrain on it")
        policy = SpiceRushPolicy(sizes).to(device)
        policy.load_state_dict(state["policy"])
        policy.eval()
        return PolicyBot(team_id, policy, device)
    if name == "expert":
        from .compare import ExpertBot  # compare.py imports torch at module level
        return ExpertBot(team_id)
    from .simulator.rival_styles import STYLES
    if name not in STYLES:
        raise SystemExit(f"unknown bot {name!r}; use policy, expert or one of {sorted(STYLES)}")
    return STYLES[name](team_id)


def play(args) -> int:
    api_key = args.api_key or os.environ.get("SPICERUSH_API_KEY")
    if not api_key:
        raise SystemExit("pass --api-key or set SPICERUSH_API_KEY")
    client = Client(args.base_url, api_key=api_key)

    def log(msg):
        print(f"{time.strftime('%H:%M:%S')} [{args.bot}] {msg}", flush=True)

    events: queue.Queue = queue.Queue()
    stop = threading.Event()
    threading.Thread(target=client.stream, args=(events, stop), daemon=True).start()
    engine = LiveEngine(client, args.playing_ticks, args.max_contract_fraction, log=log)
    bot = make_bot(args.bot, engine.team_id, args.checkpoint, engine.map, args.fallback, log=log)
    if hasattr(bot, "prepare"):  # v6 agents: capacity check and RTT calibration in the lobby
        from .live_v6 import call_prepare
        call_prepare(bot, engine, client)
    # Cross-game rival memory by public teamName (define-agent-interface D8).
    rival_memory = RivalMemory.load(args.rival_memory)
    bot.rival_memory = rival_memory
    bot.rival_names = {i: name for name, i in engine.team_index.items()}
    engine.ensure_shield_prices()
    log(f"team={engine.me} phase={engine.phase} teams={engine.team_index}")
    acted_tick = -1
    while engine.phase != FINISHED:
        try:
            event, data = events.get(timeout=bot.wake_in(engine) if hasattr(bot, "wake_in") else 0.2)
        except queue.Empty:
            event, data = None, None
        if event == "_connected":
            engine.sync_state()  # recover anything missed while disconnected
            engine.ensure_shield_prices()
        elif event == "_disconnected":
            log(f"stream lost: {data}")
        elif event == "auction":
            if engine.on_auction(data):
                engine.sync_state()
                engine.ensure_shield_prices()
        elif event == "tick":
            engine.on_tick(data)
            if engine.phase == PLAYING and acted_tick < 0:
                engine.sync_state()  # auction just ended
                engine.ensure_shield_prices()
        elif event == "zone-stats":
            engine.on_zone_stats(data)
        elif event == "market":
            engine.on_market(data)
        elif event == "contracts":
            engine.on_contracts(data)

        engine.now_ms = now_ms()
        if engine.phase == AUCTION and engine.open_rounds:
            last = engine._last_bid_attempt.get(engine.team_id, 0)
            if (bot.auction_due(engine) if hasattr(bot, "auction_due")
                    else engine.now_ms - last >= engine.rules.auction_bid_cooldown_ms):
                sid, amount = bot.decide_auction(engine)
                r = engine.round_for_store(sid)
                if r is not None and amount is not None and engine.now_ms < r.ends_at_ms:
                    engine.submit_bid(engine.team_id, r.id, amount)
        # `contracts` is the last event the server sends for a tick, so the mirror is complete.
        elif engine.phase == PLAYING and event == "contracts" and engine.tick > acted_tick:
            acted_tick = engine.tick
            engine.sync_suppliers()
            engine.public_memory.observe_tick(engine.teams, engine.map.suppliers,
                                              engine.supplier_used_capacity)
            bot.act_playing(engine)
    stop.set()
    if hasattr(bot, "summary"):
        log(f"timing: {bot.summary()}")
    board = client.get("/leaderboard")
    log(f"FINISHED leaderboard: {json.dumps(board)}")
    scores = {engine.team_index[r["teamName"]]: r["score"] for r in board if r["teamName"] in engine.team_index}
    rivals = {i: name for i, name in bot.rival_names.items() if i != engine.team_id}
    rival_memory.record_game(engine, rivals, {i: scores.get(i, 0) for i in rivals})
    rival_memory.save(args.rival_memory)
    log(f"rival memory saved: {args.rival_memory} ({len(rival_memory.stats)} teams)")
    return 0


DEFAULT_KEYS = ["alpha-key-0000000100000000000000", "beta-key-00000000200000000000000",
                "gamma-key-0000000300000000000000", "delta-key-0000000400000000000000"]


def match(args) -> int:
    """Local server only: create a game, run one `play` process per bot, print the result."""
    admin = Client(args.base_url, admin_secret=args.admin_secret)
    bots = args.bots.split(",")
    keys = args.keys.split(",") if args.keys else DEFAULT_KEYS
    if not args.keys and len(keys) < len(bots):
        # The local profile seeds only four teams. Create extra houses so a
        # practice match can use the same ten-player roster as training.
        names = [f"Training {now_ms()} {i}" for i in range(len(bots) - len(keys))]
        status, created = admin.request("POST", "/admin/teams/named-bulk", {"names": names})
        if status != 201:
            raise SystemExit(f"create practice teams -> {status}: {created}")
        keys = keys + [row["apiKey"] for row in created]
    if len(keys) < len(bots):
        raise SystemExit(f"{len(bots)} bots need {len(bots)} team keys (--keys)")
    team_ids = []
    for key in keys[:len(bots)]:
        me = Client(args.base_url, api_key=key).get("/teams/me")["teamName"]
        teams = admin.get("/admin/teams")
        team_ids.append(next(t["id"] for t in teams if t["name"] == me))
    init = {"name": "live adapter match", "tickIntervalMs": args.tick_ms, "playingTicks": args.playing_ticks,
            "auctionRoundDurationSeconds": args.round_seconds, "startingBalance": 100000,
            "participatingTeamIds": team_ids, "mapId": args.map_id,
            "maxContractDurationFraction": args.max_contract_fraction}
    status, body = admin.request("POST", "/admin/game/init", init)
    if status != 200:
        raise SystemExit(f"game init -> {status}: {body}")
    game_id = body["gameId"]
    status, body = admin.request("POST", f"/admin/game/{game_id}/publish")
    if status != 200:
        raise SystemExit(f"publish -> {status}: {body}")
    procs = []
    for bot, key in zip(bots, keys):
        cmd = [sys.executable, "-m", "bot.training.live", "play", "--base-url", args.base_url,
               "--bot", bot, "--playing-ticks", str(args.playing_ticks),
               "--max-contract-fraction", str(args.max_contract_fraction),
               "--rival-memory", f"rival_memory_{key[:12]}.json"]  # one file per team: no write race
        if args.checkpoint:
            cmd += ["--checkpoint", args.checkpoint]
        procs.append(subprocess.Popen(cmd, env={**os.environ, "SPICERUSH_API_KEY": key}))
    time.sleep(3)  # let every bot identify and open its stream before round 1
    status, body = admin.request("POST", f"/admin/game/{game_id}/start-auction")
    if status != 200:
        raise SystemExit(f"start-auction -> {status}: {body}")
    codes = [p.wait() for p in procs]
    board = Client(args.base_url, api_key=keys[0]).get("/leaderboard")  # needs a team key, not the admin secret
    print("\nFINAL LEADERBOARD")
    names = {Client(args.base_url, api_key=k).get("/teams/me")["teamName"]: b for b, k in zip(bots, keys)}
    for row in sorted(board, key=lambda r: -r["score"]):
        print(f"  {row['teamName']:<12} {names.get(row['teamName'], '?'):<16} score={row['score']:>9} "
              f"revenue={row['totalRevenue']:>9} class={row.get('classificationStatus')}")
    return max(codes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--base-url", default="http://localhost:8080")
    common.add_argument("--playing-ticks", type=int, required=True)
    common.add_argument("--max-contract-fraction", type=float, default=0.1)
    common.add_argument("--checkpoint")
    p = sub.add_parser("play", parents=[common])
    p.add_argument("--api-key")
    p.add_argument("--bot", default="strong",
                   help="style, policy, expert (v5), or v6: moe:<ckpt>, expert:<ckpt>, rule:<style>")
    p.add_argument("--fallback", default=None,
                   help="v6 bots: rule bot or expert:<ckpt> used after any model error (default champion)")
    p.add_argument("--rival-memory", default="rival_memory.json",
                   help="public per-teamName stats, read at start and updated at FINISHED")
    m = sub.add_parser("match", parents=[common])
    m.add_argument("--bots", required=True, help="comma-separated, one per team: policy, expert or a style")
    m.add_argument("--keys", help="comma-separated team keys (default: the 4 seeded local keys)")
    m.add_argument("--admin-secret", default="changeme-local")
    m.add_argument("--map-id", type=int, default=1)
    m.add_argument("--tick-ms", type=int, default=2000)
    m.add_argument("--round-seconds", type=int, default=3)
    args = parser.parse_args()
    sys.exit(play(args) if args.cmd == "play" else match(args))


if __name__ == "__main__":
    main()
