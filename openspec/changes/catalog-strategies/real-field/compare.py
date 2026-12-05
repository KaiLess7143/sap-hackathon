"""Games on the rebuilt practice map, 20 teams.   PYTHONPATH=. python compare.py [--games 40] [--ticks 500]

Seats: the bots under test (one each) and a field of the other catalog bots. Bids and pricing of
the field are our own bots, not the real opponents (see rivals/ for what those did)."""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
from multiprocessing import Pool
from pathlib import Path

from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tune_es import _play

HERE = Path(__file__).parent
TEAMS = 20
OURS = ["winner", "climber", "rival_reader_live", "queue_jumper_live", "bargain_hunter_live",
        "rival_reader", "queue_jumper_t500", "champion"]
# field: low-price suppliers of steady stock (what the logs show) and ordinary catalog bots
FIELD = ["climber", "climber", "climber", "winner", "winner", "queue_jumper_t500", "bargain_hunter_t500",
         "adaptive_snipe_t500", "sniper", "two_store", "secure_first", "value_aggr", "strong"]


def play(job: tuple) -> list[tuple]:
    seed, ticks, ours, random_maps = job
    rng = random.Random(seed)
    seats = [(n, True) for n in ours] + [(n, False) for n in FIELD[:TEAMS - len(ours)]]
    rng.shuffle(seats)
    game_map = (random_map(random.Random(f"compare-{seed}"), TEAMS) if random_maps
                else load_runtime_map(json.loads((HERE / "map.json").read_text())))
    engine = Engine(game_map, list(range(TEAMS)),
                    starting_balance=100_000, playing_ticks=ticks, rng=random.Random(rng.getrandbits(32)),
                    rules=GameRules(auction_round_duration_ms=10_000))
    bots = [STYLES[name](i) for i, (name, _) in enumerate(seats)]
    _play(engine, bots)
    worth = [engine.net_worth(i) for i in range(TEAMS)]
    out = []
    for i, (name, mine) in enumerate(seats):
        if mine:
            stores = engine.teams[i].owned_stores
            rating = st.mean([engine.store_rating[s] for s in stores]) if stores else 0.0
            out.append((name, worth[i], 1 + sum(w > worth[i] for w in worth), bool(stores), rating,
                        engine.teams[i].total_revenue))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=40)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--bots", default=",".join(OURS))
    parser.add_argument("--first-seed", type=int, default=700_000)
    parser.add_argument("--random-maps", action="store_true")
    args = parser.parse_args()
    ours = args.bots.split(",")
    with Pool(args.workers) as pool:
        games = pool.map(play, [(args.first_seed + i, args.ticks, ours, args.random_maps) for i in range(args.games)])
    print(f"{args.games} games, {args.ticks} ticks, {'random maps' if args.random_maps else 'practice map'}")
    print(f"{'bot':22}{'mean net worth':>15}{'median':>12}{'rank':>6}{'store':>7}{'rating':>8}")
    table = []
    for name in ours:
        rows = [r for g in games for r in g if r[0] == name]
        _, worth, rank, store, rating, _ = zip(*rows)
        table.append((st.mean(worth), name, st.median(worth), st.mean(rank), st.mean(store), st.mean(rating)))
    for worth, name, median, rank, store, rating in sorted(table, reverse=True):
        print(f"{name:22}{worth:15,.0f}{median:12,.0f}{rank:6.1f}{store:7.0%}{rating:8.2f}")


if __name__ == "__main__":
    main()
