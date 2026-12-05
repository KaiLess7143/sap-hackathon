"""20 teams, 500 ticks: a mixed ranking, then k copies of one strategy against the others."""
import csv
import random
import statistics as st
import time
from multiprocessing import Pool
from pathlib import Path

from bot.training.simulator.rival_styles import CATALOG
from bot.training.tournament.common import Game

TICKS, SEEDS = 500, range(100)
POOL = [*CATALOG, "strong", "adaptive", "multi_supplier"]  # no held-out styles
COPIES = (1, 5, 10, 15, 20)
OUT = Path(__file__).parent  # writes crowd500.csv next to this script


def play(job):
    """job = (label, seed, seat list). Returns one row per seat."""
    label, seed, seats = job
    e = Game(seed, [f"rule:{n}" for n in seats], playing_ticks=TICKS).run()
    worth = [e.net_worth(i) for i in range(len(seats))]
    return [(label, seed, name, worth[i], 1 + sum(w > worth[i] for w in worth), int(bool(e.teams[i].owned_stores)))
            for i, name in enumerate(seats)]


def shuffled(seats, seed):
    seats = list(seats)
    random.Random(seed).shuffle(seats)
    return seats


def run(pool, jobs):
    return [row for rows in pool.map(play, jobs, chunksize=2) for row in rows]


def stats(rows):
    worths = [r[3] for r in rows]
    return (st.mean(worths), st.median(worths), st.mean(r[4] for r in rows), st.mean(r[5] for r in rows))


if __name__ == "__main__":
    started = time.time()
    with Pool(10) as pool:
        mixed = run(pool, [("mixed", s, shuffled(POOL, s)) for s in SEEDS])
        by_bot = {n: stats([r for r in mixed if r[2] == n]) for n in POOL}
        ranking = sorted(by_bot, key=lambda n: by_bot[n][0], reverse=True)
        print(f"## Mixed field: 20 different bots, {TICKS} ticks, {len(SEEDS)} games")
        print("| bot | mean net worth | median | mean rank | wins | with store |")
        for n in ranking:
            wins = sum(r[4] == 1 for r in mixed if r[2] == n)
            m, med, rank, store = by_bot[n]
            print(f"| {n} | {m:,.0f} | {med:,.0f} | {rank:.1f} | {wins} | {store:.0%} |")
        print(f"({time.time() - started:.0f} s)", flush=True)

        focus = list(dict.fromkeys(["champion", *[n for n in ranking if n in CATALOG][:5]]))
        jobs = []
        for name in focus:
            for k in COPIES:
                for s in SEEDS:
                    others = shuffled([n for n in POOL if n != name], 10_000 + s)  # same rivals for every k
                    jobs.append((f"{name}|{k}", s, shuffled([name] * k + others[:20 - k], s)))
        crowd = run(pool, jobs)

    print(f"\n## Copies of one strategy among 20 teams ({len(SEEDS)} games per cell)")
    print("| strategy | copies | mean net worth per copy | median | mean rank | with store | rivals' mean |")
    for name in focus:
        for k in COPIES:
            mine = [r for r in crowd if r[0] == f"{name}|{k}" and r[2] == name]
            rest = [r[3] for r in crowd if r[0] == f"{name}|{k}" and r[2] != name]
            m, med, rank, store = stats(mine)
            print(f"| {name} | {k} | {m:,.0f} | {med:,.0f} | {rank:.1f} | {store:.0%} | "
                  f"{f'{st.mean(rest):,.0f}' if rest else '-'} |")
    with open(OUT / "crowd500.csv", "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["lobby", "seed", "bot", "net_worth", "rank", "has_store"])
        writer.writerows(mixed + crowd)
    print(f"\nTotal {time.time() - started:.0f} s, {len(SEEDS) + len(jobs)} games")
