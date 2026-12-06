"""Our bots (and copies of the best real teams) against several kinds of simulated field.

    python -I fields.py [--games 100] [--bots winner,climber,...] [--settings file.json]

Fields: clones = the 20 real teams on their map; other_maps = the same clones on other maps;
top_heavy = only copies of the eight best teams; calibrated = calibrated.py's market field.
Every bot plays the same seeds, in the place of one rival."""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
from bot.training.simulator.map_gen import random_snapshot  # noqa: E402
from bot.training.simulator.rival_styles import STYLES  # noqa: E402
import calibrated  # noqa: E402
from clones import DATA, NAMES, TEAMS, Clone, new_engine  # noqa: E402
from real_bidders import play  # noqa: E402

REAL_MAPS = json.loads((HERE.parent / "real_maps.json").read_text()) + [DATA["map"]]
TOP = sorted(NAMES, key=lambda n: -TEAMS[n]["net_worth"])[:8]
FIELDS = ("clones", "other_maps", "top_heavy", "calibrated")


def candidate(name: str, seat: int, seed: int, settings: dict):
    if name.startswith("copy:"):
        return Clone(seat, name[5:], seed)
    bot = STYLES[name](seat)
    if hasattr(bot, "cfg"):  # as play_live --no-snipe
        bot.cfg.update(timing="open", jump_when_securing=False)
        bot.cfg.update(settings)
    return bot


def game(job):
    """(net worth, rank, stores, cheap weak first store) of one candidate in one field."""
    field, name, seed, settings = job
    rng = random.Random(f"{field}-{seed}")
    me = rng.randrange(20)
    if field == "other_maps":
        snapshot = REAL_MAPS[seed % len(REAL_MAPS)] if seed % 2 else random_snapshot(random.Random(seed), 20)
    elif field == "calibrated":
        snapshot = REAL_MAPS[seed % len(REAL_MAPS)]
    else:
        snapshot = DATA["map"]
    engine = new_engine(snapshot, rng.getrandbits(32))
    if field == "calibrated":
        market, rivals = calibrated.Market(seed), [i for i in range(20) if i != me]
        bots = [(calibrated.STRONG if i % 2 else calibrated.WEAKER)(i, market, rivals) if i != me else None
                for i in range(20)]
    else:
        pool = [TOP[i % 8] for i in range(19)] if field == "top_heavy" else rng.sample(NAMES, 19)
        rng.shuffle(pool)
        pool.insert(me, None)
        bots = [Clone(i, n, seed) if n else None for i, n in enumerate(pool)]
    bots[me] = candidate(name, me, seed, settings)
    play(engine, bots)
    worth = [engine.net_worth(i) for i in range(20)]
    return worth[me], 1 + sum(w > worth[me] for w in worth), len(engine.teams[me].owned_stores)


def evaluate(pool, name, settings, games, first_seed):
    out = {}
    for field in FIELDS:
        rows = pool.map(game, [(field, name, first_seed + i, settings) for i in range(games)])
        worth, rank, stores = zip(*rows)
        out[field] = {"net": st.mean(worth), "median": st.median(worth), "rank": st.mean(rank),
                      "top3": sum(r <= 3 for r in rank) / games, "stores": st.mean(stores)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--first-seed", type=int, default=810_000)
    parser.add_argument("--bots", default="winner,climber,champion,rival_reader_live,queue_jumper_live,"
                                          "bargain_hunter_live,copy:Diana 2,copy:Andrei 30%,copy:Stefan 1")
    parser.add_argument("--settings", help="json {bot: settings} applied on top of the bot")
    args = parser.parse_args()
    extra = json.loads(Path(args.settings).read_text()) if args.settings else {}
    print(f"{'bot':22}" + "".join(f"| {f:^24}" for f in FIELDS) + "| mean rank")
    print(f"{'':22}" + "| net worth  rank  top 3  " * 4)
    with Pool(args.workers) as pool:
        for name in args.bots.split(","):
            r = evaluate(pool, name, extra.get(name, {}), args.games, args.first_seed)
            print(f"{name:22}" + "".join(f"| {r[f]['net'] / 1e6:6.2f}M {r[f]['rank']:5.1f} {r[f]['top3']:5.0%} " for f in FIELDS)
                  + f"| {st.mean(r[f]['rank'] for f in FIELDS):5.1f}", flush=True)


if __name__ == "__main__":
    main()
