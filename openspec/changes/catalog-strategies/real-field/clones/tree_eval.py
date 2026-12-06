"""The tree bot against apex and winner on the same games.   python -I tree_eval.py [games] [workers]"""
from __future__ import annotations

import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
import learn  # noqa: E402
from bot.training.simulator.tree_bot import TreeBot  # noqa: E402

PARTS = {"tree": ("price", "cover"), "tree-price": ("price",), "tree-stock": ("cover",)}
_plain = learn.contender
learn.contender = lambda name, seat, genes: (TreeBot(seat, PARTS[name]) if name in PARTS
                                             else _plain(name, seat, genes))
FIELDS = ("clones", "other_maps", "top_heavy", "calibrated", "bots", "rich", "poor")


def main():
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    print(f"{'bot':11}" + "".join(f"| {f:^16}" for f in FIELDS) + "| mean", flush=True)
    with Pool(workers) as pool:
        for name in ("tree", "tree-price", "tree-stock", "apex", "winner"):
            cells, scores = [], []
            for field in FIELDS:
                rows = pool.map(learn.game, [(field, name, 970_000 + i, None) for i in range(games)], chunksize=4)
                s, worth, rank = (st.mean(x) for x in zip(*rows))
                scores.append(s)
                cells.append(f"| {worth / 1e6:4.2f}M r{rank:5.1f} ")
            print(f"{name:11}" + "".join(cells) + f"| {st.mean(scores):.3f}", flush=True)


if __name__ == "__main__":
    main()
