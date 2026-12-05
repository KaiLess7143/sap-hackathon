import statistics as st
import time
from multiprocessing import Pool

from bot.training.simulator.rival_styles import CATALOG
from bot.training.tournament.common import Game

SPECS = [f"rule:{n}" for n in (*CATALOG, "strong", "adaptive", "multi_supplier")][:20]
assert len(SPECS) == 20, len(SPECS)


def one(seed):
    seats = SPECS[seed % 20:] + SPECS[:seed % 20]  # rotate seats
    start = time.perf_counter()
    e = Game(seed, seats, playing_ticks=50).run()
    secs = time.perf_counter() - start
    worth = {i: e.net_worth(i) for i in range(20)}
    ranked = sorted(worth, key=worth.get, reverse=True)
    rows = {seats[i][5:]: (worth[i], ranked.index(i) + 1, bool(e.teams[i].owned_stores)) for i in range(20)}
    return secs, rows


if __name__ == "__main__":
    t = time.perf_counter()
    results = [one(s) for s in range(20)]
    serial = time.perf_counter() - t
    t = time.perf_counter()
    with Pool(10) as pool:
        again = pool.map(one, range(20), chunksize=1)
    parallel = time.perf_counter() - t
    secs = [s for s, _ in results]
    print(f"1 core: {serial:.2f} s total; per game mean {st.mean(secs):.3f} min {min(secs):.3f} max {max(secs):.3f}")
    print(f"10 processes: {parallel:.2f} s total (includes process start)")
    print("same results in both runs:", [r for _, r in results] == [r for _, r in again])
    table = []
    for name in results[0][1]:
        w, r, q = zip(*(rows[name] for _, rows in results))
        table.append((st.mean(w), name, st.median(w), st.mean(r), r.count(1), sum(q)))
    print("| bot | mean net worth | median | mean rank | wins | with store |")
    for mean, name, med, rank, wins, q in sorted(table, reverse=True):
        print(f"| {name} | {mean:,.0f} | {med:,.0f} | {rank:.1f} | {wins} | {q}/20 |")
