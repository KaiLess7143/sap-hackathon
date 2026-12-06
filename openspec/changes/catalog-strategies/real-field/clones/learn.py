"""Search the switches and settings of learner_bot.LearnerBot (cross-entropy).

    python -I learn.py train       # writes results/learner.json after every generation
    python -I learn.py compare     # learner against apex, winner, climber on unused games

Trained on: the four fields of fields.py (copies from game 12 and a calibrated auction) and "bots":
apex, winner and climber among copies. Never trained on: copies from game 13, and an auction market that
pays 40% more or 40% less."""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
import calibrated  # noqa: E402
import clones as C  # noqa: E402
import fields as F  # noqa: E402
from bot.training.live_v6 import configure_open_bidding  # noqa: E402
from bot.training.simulator.learner_bot import DEFAULT, GENES, MODES, LearnerBot  # noqa: E402
from bot.training.simulator.rival_styles import STYLES  # noqa: E402

TRAIN = ("clones", "game17", "other_maps", "top_heavy", "calibrated", "bots")
UNSEEN = ("game13", "rich", "poor")
G12 = C.TEAMS
G13 = json.loads((HERE / "profiles_game13.json").read_text())
G17 = json.loads((HERE / "profiles_game17.json").read_text())
# the teams of the latest game that played (those without a store never bid in it)
T17 = {n: p for n, p in G17["teams"].items() if p["stores"]}
SAVED = HERE / "results" / "learner.json"


def contender(name, seat, genes):
    if name == "learner":
        return LearnerBot(seat, genes)
    bot = STYLES[name](seat)
    configure_open_bidding(bot, True, ())  # as play_live --no-snipe
    return bot


def game(job):
    """(score, net worth, rank) of one contender: net worth over the game's mean net worth."""
    field, name, seed, genes = job
    rng = random.Random(f"{field}-{seed}")
    me = rng.randrange(20)
    C.TEAMS = G12
    if field in ("other_maps", "top_heavy", "bots"):  # the latest rivals: half of these games
        C.TEAMS = T17 if seed % 2 == 0 or field == "top_heavy" else G12
    scale = {"rich": 1.4, "poor": 0.6}.get(field)
    if field in ("calibrated", "rich", "poor"):
        engine = C.new_engine(F.REAL_MAPS[seed % len(F.REAL_MAPS)], rng.getrandbits(32))
        market, rivals = calibrated.Market(seed), [i for i in range(20) if i != me]
        if scale:
            plain = market.caps_for
            market.caps_for = lambda *a: {t: int(c * scale) for t, c in plain(*a).items()}
        bots = [(calibrated.STRONG if i % 2 else calibrated.WEAKER)(i, market, rivals) if i != me else None
                for i in range(20)]
    else:
        if field == "other_maps":
            snapshot = (F.REAL_MAPS[seed % len(F.REAL_MAPS)] if seed % 2
                        else F.random_snapshot(random.Random(seed), 20))
        else:
            snapshot = G13["map"] if field == "game13" else G17["map"] if field == "game17" else C.DATA["map"]
        engine = C.new_engine(snapshot, rng.getrandbits(32))
        if field == "game13":
            C.TEAMS = G13["teams"]
        elif field == "game17":
            C.TEAMS = T17
        names = list(C.TEAMS)
        if field == "top_heavy":
            top = sorted(names, key=lambda n: -C.TEAMS[n]["net_worth"])[:8]
            pool = [top[i % 8] for i in range(19)]
        else:
            pool = rng.sample(names, min(19, len(names)))
            pool += [rng.choice(names) for _ in range(19 - len(pool))]
        if field == "bots":
            pool = pool[:11] + ["!apex"] * 3 + ["!winner"] * 3 + ["!climber"] * 2
        rng.shuffle(pool)
        pool.insert(me, None)
        bots = [None if n is None else contender(n[1:], i, None) if n.startswith("!") else C.Clone(i, n, seed)
                for i, n in enumerate(pool)]
    bots[me] = contender(name, me, genes)
    C.play(engine, bots)
    worth = [engine.net_worth(i) for i in range(20)]
    score = worth[me] / max(1.0, st.mean(worth)) if engine.teams[me].owned_stores else -1.0
    return score, worth[me], 1 + sum(w > worth[me] for w in worth)


def decode(unit, switches):
    genes = {n: round(l + min(1.0, max(0.0, unit[n])) * (h - l), 4) for n, (l, h, _) in GENES.items()}
    return {**genes, **switches}


def train(args):
    mean = {n: (d - l) / (h - l) for n, (l, h, d) in GENES.items()}
    spread = {n: 0.25 for n in GENES}
    chance = {m: {o: 1 / len(options) for o in options} for m, options in MODES.items()}
    previous = Path(args.start) if args.start else HERE / "results" / "learner_v1.json"
    if previous.exists():  # start from what the first search found, still spread widely
        saved = json.loads(previous.read_text())
        for m, p in saved.get("switch_chances", {}).items() if args.start else ():
            if m in chance:
                chance[m].update(p)
        for n, value in saved["genes"].items():
            if n in GENES:
                low, high, _ = GENES[n]
                mean[n] = min(1.0, max(0.0, (value - low) / (high - low)))
    global SAVED
    SAVED = Path(args.out).resolve() if args.out else SAVED
    rng, started = random.Random(f"learner-{args.seed}" if args.seed else "learner"), time.time()
    SAVED.parent.mkdir(exist_ok=True)

    def draw():
        return {m: rng.choices(list(p), list(p.values()))[0] for m, p in chance.items()}

    with Pool(args.workers) as pool:
        best_so_far = None
        for generation in range(args.generations):
            people = [({n: rng.gauss(mean[n], spread[n]) for n in GENES}, draw()) for _ in range(args.population - 2)]
            people.append((dict(mean), {m: max(p, key=p.get) for m, p in chance.items()}))  # the centre
            people.append(best_so_far or ({n: (d - l) / (h - l) for n, (l, h, d) in GENES.items()},
                                          {m: DEFAULT[m] for m in MODES}))
            first = 870_000 + 1000 * generation + 100_000_000 * args.seed
            jobs = [(f, "learner", first + i, decode(u, s)) for u, s in people for f in TRAIN for i in range(args.games)]
            rows = pool.map(game, jobs, chunksize=4)
            size = len(TRAIN) * args.games
            scores = [st.mean(r[0] for r in rows[i:i + size]) for i in range(0, len(rows), size)]
            ranked = sorted(range(len(people)), key=lambda i: -scores[i])
            elite = [people[i] for i in ranked[:max(8, args.population // 5)]]
            best_so_far = elite[0]
            floor = max(0.03, 0.12 * (1 - generation / args.generations))
            for n in GENES:
                xs = [min(1.0, max(0.0, u[n])) for u, _ in elite]
                mean[n], spread[n] = st.mean(xs), max(floor, st.pstdev(xs))
            for m, options in MODES.items():
                for o in options:  # never fully drop an option early
                    share = sum(s[m] == o for _, s in elite) / len(elite)
                    chance[m][o] = max(0.04, 0.3 * chance[m][o] + 0.7 * share)
            centre = decode(mean, {m: max(p, key=p.get) for m, p in chance.items()})
            SAVED.write_text(json.dumps({"generation": generation + 1, "genes": centre,
                                         "switch_chances": chance}, indent=1) + "\n")
            print(f"gen {generation + 1}/{args.generations}: best {scores[ranked[0]]:.3f} centre {scores[-2]:.3f} "
                  + " ".join(f"{m}={max(p, key=p.get)}" for m, p in chance.items())
                  + f" ({time.time() - started:.0f}s)", flush=True)


def compare(args):
    global SAVED
    SAVED = Path(args.out).resolve() if args.out else SAVED
    genes = json.loads(SAVED.read_text())["genes"]
    fields = TRAIN + UNSEEN
    print(f"{'bot':10}" + "".join(f"| {f:^16}" for f in fields) + "| trained | unseen")
    with Pool(args.workers) as pool:
        for name in ("learner", "apex", "winner", "climber"):
            cells, scores = [], {}
            for field in fields:
                rows = pool.map(game, [(field, name, 970_000 + i, genes) for i in range(args.validation)], chunksize=4)
                s, worth, rank = (st.mean(x) for x in zip(*rows))
                scores[field] = s
                cells.append(f"| {worth / 1e6:4.2f}M r{rank:5.1f} ")
            print(f"{name:10}" + "".join(cells) + f"| {st.mean(scores[f] for f in TRAIN):7.3f} "
                  f"| {st.mean(scores[f] for f in UNSEEN):6.3f}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("train", "compare"))
    parser.add_argument("--workers", type=int, default=7)
    parser.add_argument("--generations", type=int, default=30)
    parser.add_argument("--population", type=int, default=48)
    parser.add_argument("--games", type=int, default=4, help="per field and candidate")
    parser.add_argument("--validation", type=int, default=200, help="per field")
    parser.add_argument("--seed", type=int, default=0, help="another number: an independent search")
    parser.add_argument("--start", help="continue from a saved result file")
    parser.add_argument("--out", help="result file; default results/learner.json")
    args = parser.parse_args()
    (train if args.command == "train" else compare)(args)


if __name__ == "__main__":
    main()
