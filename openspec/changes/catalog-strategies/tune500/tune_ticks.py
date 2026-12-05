"""Find the best tuned model for each game length.

    PYTHONPATH=. python openspec/changes/catalog-strategies/tune500/tune_ticks.py --ticks 50,100,250,500 --workers 10

For every length: rank all bots (20 teams), tune the best seven with tune500.py's
search, then play the seven results on the same unused games and keep the best one.
500 ticks reuses the finished tune500 results. Each winner is written to
best/ticks_NNN.json (one file per length, so two machines never edit the same file),
which best_model.py reads. Finished bots are skipped on a rerun.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import time
from multiprocessing import Pool
from pathlib import Path

import tune500 as base
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import CATALOG, STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tune_es import _play

HERE = Path(__file__).parent
_DEFAULT_MAP = None


def _init(ticks: int) -> None:
    base.TICKS = ticks  # every worker process needs the game length


def mixed_game(seed: int) -> dict:
    """All bots of the pool in one lobby: score per bot."""
    global _DEFAULT_MAP
    if _DEFAULT_MAP is None:
        _DEFAULT_MAP = load_map()
    rng = random.Random(seed)
    game_map = _DEFAULT_MAP if seed % 2 == 0 else random_map(rng, base.TEAMS)
    seats = list(base.POOL)
    rng.shuffle(seats)
    engine = Engine(game_map, list(range(len(seats))), starting_balance=100_000, playing_ticks=base.TICKS,
                    rng=random.Random(rng.getrandbits(32)), rules=GameRules(auction_round_duration_ms=10_000))
    _play(engine, [STYLES[name](i) for i, name in enumerate(seats)])
    worth = [engine.net_worth(i) for i in range(len(seats))]
    return {name: (sum(w < worth[i] for w in worth) / (len(seats) - 1) if engine.teams[i].owned_stores else -1.0,
                   worth[i]) for i, name in enumerate(seats)}


def top_bots(pool, ticks: int, folder: Path, args) -> list[str]:
    if ticks == 500:  # the seven that tune500.py already tuned
        return base.TOP7.split(",")
    saved = folder / "ranking.txt"
    games = pool.map(mixed_game, range(500_000, 500_000 + args.ranking_games), chunksize=2)
    rows = sorted(((st.mean(g[n][0] for g in games), st.mean(g[n][1] for g in games), n) for n in base.POOL),
                  reverse=True)
    text = [f"Ranking of untuned bots at {ticks} ticks, {len(games)} games"]
    text += [f"  {i:>2}. {n:<16} score {s:+.3f}  net worth {w:>11,.0f}" for i, (s, w, n) in enumerate(rows, 1)]
    saved.write_text("\n".join(text) + "\n")
    print("\n".join(text), flush=True)
    return [n for _, _, n in rows if n in CATALOG][:args.top]


def pick_best(pool, ticks: int, folder: Path, names: list[str], args) -> dict:
    """Same unused games for every candidate; the tuned settings count only if proven better."""
    seeds = range(300_000, 300_000 + args.final_games)
    table = []
    for name in names:
        path = folder / f"{name}.json"
        if not path.exists():
            continue
        report = json.loads(path.read_text())
        settings = report["tuned_settings"] if report["better"] else {}
        row = base.summary(pool.map(base.play, [(name, settings, s) for s in seeds], chunksize=2))
        table.append({"bot": name, "tuned": bool(settings), "settings": settings, **row})
    table.sort(key=lambda r: -r["score"])
    print(f"\n=== LEADERBOARD at {ticks} ticks ({args.final_games} unused games) ===", flush=True)
    for place, r in enumerate(table, 1):
        print(f"  {place}. {r['bot']:<16} {'tuned  ' if r['tuned'] else 'untuned'} score {r['score']:+.3f}  "
              f"net worth {r['net_worth']:>11,}  with store {r['with_store']:.0%}", flush=True)
    return table[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ticks", default="50,100,250,500")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--top", type=int, default=7)
    parser.add_argument("--ranking-games", type=int, default=200)
    parser.add_argument("--final-games", type=int, default=400)
    parser.add_argument("--generations", type=int, default=8)
    parser.add_argument("--population", type=int, default=16)
    parser.add_argument("--games", type=int, default=30)
    parser.add_argument("--validation", type=int, default=400)
    parser.add_argument("--out", help="output folder; default: this folder")
    args = parser.parse_args()
    root = Path(args.out) if args.out else HERE
    (root / "best").mkdir(parents=True, exist_ok=True)
    for ticks in [int(t) for t in args.ticks.split(",")]:
        started = time.time()
        folder = root / "results" if ticks == 500 else root / "results" / f"t{ticks:03d}"
        folder.mkdir(parents=True, exist_ok=True)
        print(f"\n############ {ticks} ticks ############", flush=True)
        with Pool(args.workers, initializer=_init, initargs=(ticks,)) as pool:
            names = top_bots(pool, ticks, folder, args)
            print(f"tuning at {ticks} ticks: {', '.join(names)}", flush=True)
            base.OUT = folder
            for name in names:
                base.tune(pool, name, args)
            winner = pick_best(pool, ticks, folder, names, args)
        (root / "best" / f"ticks_{ticks:03d}.json").write_text(json.dumps(winner, indent=1))
        print(f"BEST at {ticks} ticks: {winner['bot']} ({'tuned' if winner['tuned'] else 'untuned'}), "
              f"{(time.time() - started) / 60:.0f} min", flush=True)


if __name__ == "__main__":
    main()
