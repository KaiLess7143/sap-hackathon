"""400 games of 500 ticks on fresh random maps, with frozen bots, and a full log of every game.

    PYTHONPATH=. python openspec/changes/catalog-strategies/tune500/games500.py --workers 10

Lobby: the 20 different bots. The seven trained at 500 ticks use their tuned settings
where those were proven better; nothing is trained or changed here. Game seeds are
drawn once at random (saved in seeds.json) and every map is new: no default map, no
map repeated, none equal to a map used in training or validation.
Each game is one gzipped JSON-lines file; the format is described in the README the
script writes next to the logs.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import secrets
import statistics as st
import time
from multiprocessing import Pool
from pathlib import Path

import tune500 as base
from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.map_gen import random_map, random_snapshot
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tune_es import _play

HERE = Path(__file__).parent
TEAMS, TICKS = 20, 500
# game seeds that generated maps earlier (training, validation, other owners' evaluation seeds)
USED_SEEDS = [range(0, 10_500), range(100_000, 100_500), range(200_000, 200_500),
              range(300_000, 300_500), range(500_000, 500_500)]

README = """# games500: logs of 400 games, 500 ticks, 20 teams

One file per game, `<seed>.jsonl.gz`, one JSON object per line, in time order.

1. header `{"p":"h", seed, ticks, starting_balance, rules, map, seats}`; `seats[team]` = bot name, tuned flag, settings.
2. auction step `{"p":"a", t, rounds, owner, bal, bids}`: state before the bots decide, then the bids sent.
   `rounds` = [round, store, ends_at_ms, leading team or -1, leading amount]; `bids` = [team, round, amount, accepted 0/1]
   in arrival order. A team without a bid passed.
3. playing tick `{"p":"t", tick, owner, price, stock, rating, used, bal, rev, contracts, order, actions}`: state before the
   bots act. `used` = capacity taken per supplier; `contracts` = [id, team, store, supplier, qty per tick, status,
   start tick or -1, end tick] (queued or active); bots act one after another in `order`.
   `actions` = [team, "price", store, price, ok] | [team, "contract", store, supplier, qty, price, duration, id or null]
   | [team, "cancel", contract id, refund or null].
4. end `{"p":"end", net_worth, rank, stores}`.

A transformer gets (observation, action) pairs: the observation of a team is the state line, its action is that team's
bids or actions on the same line (none = wait).
"""


def used_signatures() -> set[str]:
    return {json.dumps(random_snapshot(random.Random(seed), TEAMS), sort_keys=True)
            for block in USED_SEEDS for seed in block}


def snapshot_for(seed: int) -> dict:
    return random_snapshot(random.Random(f"games500-map-{seed}"), TEAMS)


def lineup(results: Path) -> list[tuple[str, dict]]:
    """(bot, frozen settings) for the 20 seats; settings are empty for untuned bots."""
    out = []
    for name in base.POOL:
        path = results / f"{name}.json"
        report = json.loads(path.read_text()) if path.exists() else None
        out.append((name, report["tuned_settings"] if report and report["better"] else {}))
    return out


def setup(seed: int, bots_spec: list):
    rng = random.Random(seed)
    seats = list(bots_spec)
    rng.shuffle(seats)
    snapshot = snapshot_for(seed)
    engine = Engine(load_runtime_map(snapshot), list(range(TEAMS)), starting_balance=100_000, playing_ticks=TICKS,
                    rng=random.Random(rng.getrandbits(32)), rules=GameRules(auction_round_duration_ms=10_000))
    bots = []
    for i, (name, settings) in enumerate(seats):
        bot = STYLES[name](i)
        if settings:
            bot.cfg.update(settings)
        bots.append(bot)
    return engine, bots, seats, snapshot


def balances(engine) -> list[int]:
    return [engine.teams[i].balance for i in range(TEAMS)]


def play(job: tuple) -> dict:
    seed, bots_spec, folder = job
    engine, bots, seats, snapshot = setup(seed, bots_spec)
    header = {"p": "h", "seed": seed, "ticks": TICKS, "starting_balance": engine.starting_balance,
              "rules": {"reservation_price": engine._reservation_price,
                        "demand_per_customer": engine.rules.demand_per_customer,
                        "cancel_penalty_percent": engine.rules.contract_cancel_penalty_percent,
                        "auction_round_ms": engine.rules.auction_round_duration_ms,
                        "max_contract_ticks": engine.max_duration_ticks(),
                        "max_stores_per_team": engine.max_stores_per_team},
              "map": snapshot,
              "seats": [{"bot": n, "tuned": bool(s), "settings": getattr(bots[i], "cfg", {})}
                        for i, (n, s) in enumerate(seats)]}
    actions: list = []

    def record(method: str, kind: str, shape) -> None:
        original = getattr(engine, method)

        def wrapped(*args):
            result = original(*args)
            actions.append([args[0], kind, *shape(args, result)])
            return result

        setattr(engine, method, wrapped)

    record("set_price", "price", lambda a, r: [a[1], a[2], int(bool(r))])
    record("sign_contract", "contract",
           lambda a, r: [a[1], a[2], a[3], a[4], a[5], getattr(r, "id", r)])
    record("cancel_contract", "cancel", lambda a, r: [a[1], r])

    path = Path(folder) / f"{seed}.jsonl.gz"
    partial = path.with_suffix(".part")
    with gzip.open(partial, "wt", compresslevel=6) as out:
        def write(line: dict) -> None:
            out.write(json.dumps(line, separators=(",", ":")) + "\n")

        write(header)
        # the same loop as tune_es._play, with the state and every call written down
        while engine.phase == AUCTION:
            state = {"p": "a", "t": engine.now_ms,
                     "rounds": [[r.id, r.store_id, r.ends_at_ms,
                                 r.high_bid.team_id if r.high_bid else -1,
                                 r.high_bid.amount if r.high_bid else 0] for r in engine.open_rounds],
                     "owner": list(engine.store_owner), "bal": balances(engine)}
            requests = []
            for bot in bots:
                store, amount = bot.decide_auction(engine)
                auction = engine.round_for_store(store)
                if auction and amount is not None:
                    requests.append((bot.team_id, auction.id, amount))
            engine.rng.shuffle(requests)
            state["bids"] = [[*request, int(bool(engine.submit_bid(*request)))] for request in requests]
            write(state)
            engine.advance_auction(1000)
        while engine.phase == PLAYING:
            order = list(bots)
            engine.rng.shuffle(order)
            state = {"p": "t", "tick": engine.tick, "owner": list(engine.store_owner),
                     "price": list(engine.store_price), "stock": list(engine.store_stock),
                     "rating": [round(r, 3) for r in engine.store_rating],
                     "used": list(engine.supplier_used_capacity), "bal": balances(engine),
                     "rev": [engine.teams[i].total_revenue for i in range(TEAMS)],
                     "contracts": [[c.id, c.team_id, c.store_id, c.supplier_id, c.quantity_per_tick, c.status,
                                    -1 if c.start_tick is None else c.start_tick, c.end_tick]
                                   for i in range(TEAMS) for c in engine.teams[i].contracts.values()
                                   if c.status in ("QUEUED", "ACTIVE")],
                     "order": [bot.team_id for bot in order]}
            actions.clear()
            for bot in order:
                bot.act_playing(engine)
            state["actions"] = list(actions)
            write(state)
            engine.step_tick()
        worth = [engine.net_worth(i) for i in range(TEAMS)]
        stores = [sorted(engine.teams[i].owned_stores) for i in range(TEAMS)]
        rank = [1 + sum(w > worth[i] for w in worth) for i in range(TEAMS)]
        write({"p": "end", "net_worth": worth, "rank": rank, "stores": stores})
    partial.replace(path)
    return {"seed": seed, "bots": [n for n, _ in seats], "net_worth": worth, "rank": rank,
            "store": [bool(s) for s in stores]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", help="output folder; default: games500/ next to this file")
    args = parser.parse_args()
    root = Path(args.out) if args.out else HERE / "games500"
    logs = root / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    started = time.time()

    seeds_path = root / "seeds.json"
    if seeds_path.exists():
        seeds = json.loads(seeds_path.read_text())
    else:
        seen, seeds = used_signatures(), []
        while len(seeds) < args.games:
            seed = 10**9 + secrets.randbits(40)
            signature = json.dumps(snapshot_for(seed), sort_keys=True)
            if signature not in seen:  # never a map used before or twice here
                seen.add(signature)
                seeds.append(seed)
        seeds_path.write_text(json.dumps(seeds))
    spec = lineup(base.OUT)
    tuned = [n for n, s in spec if s]
    print(f"{len(seeds)} games, {TICKS} ticks, random maps; tuned bots: {', '.join(tuned)}", flush=True)
    rows = []
    with Pool(args.workers) as pool:
        for row in pool.imap_unordered(play, [(s, spec, str(logs)) for s in seeds]):
            rows.append(row)
            if len(rows) % 50 == 0:
                print(f"  {len(rows)}/{len(seeds)} games, {time.time() - started:.0f}s", flush=True)
    rows.sort(key=lambda r: r["seed"])

    # check: the same games without logging end the same way
    for row in rows[:3]:
        engine, bots, _, _ = setup(row["seed"], spec)
        _play(engine, bots)
        assert [engine.net_worth(i) for i in range(TEAMS)] == row["net_worth"], "logging changed a game"

    maps = [snapshot_for(s) for s in seeds]
    stores = [len(m["state"]["stores"]) for m in maps]
    zones = [len(m["state"]["zones"]) for m in maps]
    table = []
    for name, settings in spec:
        mine = [(r["net_worth"][i], r["rank"][i], r["store"][i],
                 sum(w < r["net_worth"][i] for w in r["net_worth"]) / (TEAMS - 1) if r["store"][i] else -1.0)
                for r in rows for i, n in enumerate(r["bots"]) if n == name]
        worth, rank, store, score = zip(*mine)
        table.append((st.mean(score), 1.96 * st.stdev(score) / math.sqrt(len(score)), name, bool(settings),
                      st.mean(worth), st.median(worth), st.mean(rank), rank.count(1), st.mean(store)))
    table.sort(reverse=True)
    size = sum(p.stat().st_size for p in logs.glob("*.jsonl.gz"))
    lines = [f"# {len(rows)} games, {TICKS} ticks, {TEAMS} different bots, random maps", "",
             f"Maps: {len({json.dumps(m, sort_keys=True) for m in maps})} different maps, "
             f"{min(zones)}-{max(zones)} zones, {min(stores)}-{max(stores)} stores. "
             f"Logs: {len(list(logs.glob('*.jsonl.gz')))} files, {size / 1e6:.0f} MB. "
             f"Time: {time.time() - started:.0f} s. Checked: 3 games replayed without logging end the same.", "",
             "| place | bot | settings | score ± 95% | mean net worth | median | mean rank | wins | with store |",
             "|---|---|---|---|---|---|---|---|---|"]
    for place, (score, half, name, is_tuned, worth, median, rank, wins, store) in enumerate(table, 1):
        lines.append(f"| {place} | {name} | {'tuned' if is_tuned else 'original'} | {score:+.3f} ± {half:.3f} "
                     f"| {worth:,.0f} | {median:,.0f} | {rank:.1f} | {wins} | {store:.0%} |")
    report = "\n".join(lines) + "\n"
    (root / "report.md").write_text(report)
    (root / "README.md").write_text(README)
    print(report, flush=True)


if __name__ == "__main__":
    main()
