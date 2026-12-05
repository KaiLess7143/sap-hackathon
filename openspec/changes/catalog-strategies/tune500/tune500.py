"""Search better constant settings for catalog bots at 500 ticks, 20 teams.

    PYTHONPATH=. python openspec/changes/catalog-strategies/tune500/tune500.py --workers 10

Cross-entropy search over the numeric settings of `CatalogBot.cfg` (the bot keeps
its rules). Half of the games use the default map, half a random legal map. Rivals
are the other catalog bots plus three old styles; in half of the games some of them
are replaced by untuned copies of the bot itself (crowding). A game scores the
fraction of rivals beaten, or -1 without a store. The bots in rival_styles.py are
not changed: results are written next to this file, in results/<bot>.json.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from bot.training.param_mlp import Param, param_space
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import CATALOG, STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tune_es import _play

TOP7 = "sniper,queue_jumper,rival_reader,bargain_hunter,champion,adaptive_snipe,lean_jit"
POOL = [*CATALOG, "strong", "adaptive", "multi_supplier"]  # no held-out styles
TEAMS, TICKS = 20, 500
OUT = Path(__file__).parent / "results"
_DEFAULT_MAP = None


def space_for(name: str) -> list[Param]:
    space = param_space(name)
    cfg = STYLES[name](0).cfg
    if cfg["max_duration"]:  # lean_jit: its own contract settings are tunable too
        space += [Param("max_duration", 2, 10, cfg["max_duration"], True),
                  Param("n_suppliers", 1, 4, cfg["n_suppliers"], True)]
    return space


def decode(space: list[Param], x) -> dict:
    """x = 0 gives the untuned settings; one unit is the whole allowed range."""
    out = {}
    for p, z in zip(space, x):
        value = min(p.high, max(p.low, p.default + float(z) * (p.high - p.low)))
        out[p.name] = int(round(value)) if p.integer else round(value, 4)
    return out


def play(job: tuple) -> tuple:
    """job = (bot, settings, seed). Returns (score, net worth, has store, default map)."""
    global _DEFAULT_MAP
    name, settings, seed = job
    if _DEFAULT_MAP is None:
        _DEFAULT_MAP = load_map()
    rng = random.Random(seed)
    default = seed % 2 == 0
    game_map = _DEFAULT_MAP if default else random_map(rng, TEAMS)
    others = rng.sample([n for n in POOL if n != name], TEAMS - 1)
    copies = rng.choice((0, 0, 4, 9))
    others[:copies] = [name] * copies
    seats = [*others, "me"]
    rng.shuffle(seats)
    mine = seats.index("me")
    engine = Engine(game_map, list(range(TEAMS)), starting_balance=100_000, playing_ticks=TICKS,
                    rng=random.Random(rng.getrandbits(32)), rules=GameRules(auction_round_duration_ms=10_000))
    bots = [STYLES[name if i == mine else seat](i) for i, seat in enumerate(seats)]
    bots[mine].cfg.update(settings)
    _play(engine, bots)
    worth = engine.net_worth(mine)
    has_store = bool(engine.teams[mine].owned_stores)
    score = sum(engine.net_worth(i) < worth for i in range(TEAMS) if i != mine) / (TEAMS - 1) if has_store else -1.0
    return score, worth, has_store, default


def summary(rows: list[tuple]) -> dict:
    return {"games": len(rows), "score": round(st.mean(r[0] for r in rows), 4),
            "net_worth": round(st.mean(r[1] for r in rows)),
            "with_store": round(st.mean(r[2] for r in rows), 4)}


def changed(space: list[Param], settings: dict) -> str:
    """The settings that differ from the untuned bot, as 'name default->value'."""
    parts = [f"{p.name} {p.default:g}->{settings[p.name]:g}" for p in space
             if abs(settings[p.name] - p.default) > 1e-9]
    return ", ".join(parts) or "none"


def evaluate(pool, jobs: list, size: int, label: str, space: list[Param] | None = None) -> list[tuple]:
    """Plays the jobs in order and prints one line for every `size` finished games.
    With `space`, also the settings that line was played with."""
    rows = []
    for row in pool.imap(play, jobs, chunksize=2):
        rows.append(row)
        if len(rows) % size == 0:
            block = summary(rows[-size:])
            print(f"    {label} {len(rows) // size:>2}/{len(jobs) // size}: score {block['score']:+.3f} "
                  f"net worth {block['net_worth']:>11,} with store {block['with_store']:.0%}", flush=True)
            if space:
                print(f"        changes: {changed(space, jobs[len(rows) - 1][1])}", flush=True)
    return rows


def leaderboard(space: list[Param], jobs: list, rows: list, size: int) -> None:
    """The five best candidates of a generation; number 1 is the settings the search is at."""
    blocks = [(summary(rows[i:i + size]), i // size + 1, jobs[i][1]) for i in range(0, len(rows), size)]
    print("  --- candidate leaderboard ---", flush=True)
    print("  place  candidate   score    net worth  store", flush=True)
    for place, (block, number, settings) in enumerate(sorted(blocks, key=lambda b: -b[0]["score"])[:5], 1):
        print(f"  {place:>5}  {number:>9}  {block['score']:+.3f}  {block['net_worth']:>11,}  {block['with_store']:>4.0%}\n"
              f"         {changed(space, settings)}", flush=True)


def parameter_table(space: list[Param], previous: dict, current: dict) -> None:
    print("  --- parameters (untuned -> previous generation -> now) ---", flush=True)
    for p in space:
        mark = "" if previous[p.name] == current[p.name] else ("  up" if current[p.name] > previous[p.name] else "  down")
        print(f"  {p.name:<14} {p.default:>8g} -> {previous[p.name]:>8g} -> {current[p.name]:>8g}{mark}", flush=True)


def bot_leaderboard() -> None:
    reports = [json.loads(path.read_text()) for path in sorted(OUT.glob("*.json"))]
    print("\n=== LEADERBOARD of finished bots (validation score, 1.0 = beats everyone) ===", flush=True)
    for place, r in enumerate(sorted(reports, key=lambda r: -max(r["tuned"]["score"], r["untuned"]["score"])), 1):
        print(f"  {place}. {r['bot']:<15} untuned {r['untuned']['score']:+.3f} ({r['untuned']['net_worth']:,}) "
              f"tuned {r['tuned']['score']:+.3f} ({r['tuned']['net_worth']:,}) "
              f"{'BETTER' if r['better'] else 'not proven better'}", flush=True)


def tune(pool, name: str, args) -> None:
    target = OUT / f"{name}.json"
    if target.exists():
        print(f"{name}: done before, skipped", flush=True)
        return
    started = time.time()
    space = space_for(name)
    rng = np.random.default_rng(len(name))
    mean, std = np.zeros(len(space)), np.full(len(space), 0.2)
    history = []
    print(f"\n=== {name}: tuning {len(space)} settings: " + ", ".join(f"{p.name}={p.default:g}" for p in space), flush=True)
    for g in range(args.generations):
        candidates = [mean] + [mean + std * rng.standard_normal(len(space)) for _ in range(args.population - 1)]
        seeds = range(g * args.games, (g + 1) * args.games)  # same games for every candidate
        jobs = [(name, decode(space, x), s) for x in candidates for s in seeds]
        began = time.time()
        print(f"  generation {g + 1}/{args.generations} (candidate 1 = current settings)", flush=True)
        previous = decode(space, mean)
        rows = evaluate(pool, jobs, args.games, "candidate", space)
        fitness = [st.mean(r[0] for r in rows[i * args.games:(i + 1) * args.games]) for i in range(len(candidates))]
        elite = np.array([candidates[i] for i in np.argsort(fitness)[::-1][:max(2, args.population // 4)]])
        mean = elite.mean(axis=0)
        std = np.maximum(0.04, 0.4 * std + 0.6 * elite.std(axis=0))
        history.append({"generation": g + 1, "best": round(max(fitness), 4), "current": round(fitness[0], 4)})
        left = (args.generations - g - 1) * (time.time() - began) / 60
        leaderboard(space, jobs, rows, args.games)
        parameter_table(space, previous, decode(space, mean))
        print(f"{name} {g + 1}/{args.generations} best={max(fitness):.3f} current={fitness[0]:.3f} "
              f"took {time.time() - began:.0f}s, about {left:.0f} min of search left for this bot", flush=True)

    # validation on unused games, untuned against tuned, paired by seed
    seeds = range(100_000, 100_000 + args.validation)
    tuned = decode(space, mean)
    print(f"  validation on {args.validation} unused games, untuned then tuned", flush=True)
    before = evaluate(pool, [(name, {}, s) for s in seeds], max(1, args.validation // 4), "untuned part")
    after = evaluate(pool, [(name, tuned, s) for s in seeds], max(1, args.validation // 4), "tuned part")

    def paired(index: int, keep) -> list:
        diff = [a[index] - b[index] for a, b in zip(after, before) if keep(b)]
        return [round(st.mean(diff), 4), round(1.96 * st.stdev(diff) / math.sqrt(len(diff)), 4)]

    report = {"bot": name, "minutes": round((time.time() - started) / 60, 1),
              "untuned_settings": {p.name: p.default for p in space}, "tuned_settings": tuned,
              "untuned": summary(before), "tuned": summary(after),
              "score_diff_ci95": paired(0, lambda r: True), "net_worth_diff_ci95": paired(1, lambda r: True),
              "score_diff_default_map": paired(0, lambda r: r[3]), "score_diff_random_maps": paired(0, lambda r: not r[3]),
              "history": history}
    report["better"] = report["score_diff_ci95"][0] > report["score_diff_ci95"][1]
    target.write_text(json.dumps(report, indent=1))
    print(f"{name}: score {report['untuned']['score']:.3f} -> {report['tuned']['score']:.3f} "
          f"diff {report['score_diff_ci95']} better={report['better']} ({report['minutes']} min)\n"
          f"  net worth {report['untuned']['net_worth']:,} -> {report['tuned']['net_worth']:,}, "
          f"with store {report['untuned']['with_store']:.0%} -> {report['tuned']['with_store']:.0%}\n"
          f"  changed: {changed(space, tuned)}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bots", default=TOP7)
    parser.add_argument("--generations", type=int, default=8)
    parser.add_argument("--population", type=int, default=16)
    parser.add_argument("--games", type=int, default=30, help="per candidate and generation")
    parser.add_argument("--validation", type=int, default=400)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", help="results folder; default: results/ next to this file")
    args = parser.parse_args()
    global OUT
    OUT = Path(args.out) if args.out else OUT
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(args.workers) as pool:
        for name in args.bots.split(","):
            tune(pool, name, args)
            bot_leaderboard()


if __name__ == "__main__":
    main()
