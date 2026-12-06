"""Does the simulation predict a game it was not built from?

    python -I heldout.py        # profiles.json = game 12, profiles_game13.json = game 13

1. Teams present in both games: copies built from game 12, playing on the map of game 13.
2. Our two bots (the real code, not copies) among the copies of the other 18 teams of game 13,
   against what they really got there. In that game winner still had the rule fixed afterwards."""
from __future__ import annotations

import inspect
import json
import random
import statistics as st
import sys
import textwrap
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
import clones as C  # noqa: E402
from bot.training.simulator import live_styles  # noqa: E402
from bot.training.simulator.rival_styles import STYLES  # noqa: E402

G12 = json.loads((HERE / "profiles.json").read_text())
G13 = json.loads((HERE / "profiles_game13.json").read_text())
OURS = {"Echipa 13": "winner", "Echipa 14": "climber"}


def old_winner_rule() -> None:
    """The rule winner played game 13 with."""
    if getattr(live_styles.Winner, "_old", False):
        return  # a worker runs many games
    live_styles.Winner._old = True
    source = textwrap.dedent(inspect.getsource(live_styles.Winner._cap))
    space = dict(vars(live_styles))
    exec(source.replace("frac = 0.0  # no cheap", "frac = 0.03  # old", 1), space)
    live_styles.Winner._cap = space["_cap"]


def run(names, bots_for, seed):
    engine = C.new_engine(G13["map"], seed)
    order = list(names)
    random.Random(seed).shuffle(order)
    C.play(engine, [bots_for(i, name, seed) for i, name in enumerate(order)])
    return {name: engine.net_worth(i) for i, name in enumerate(order)}


def mirror13(seed):
    C.TEAMS = G13["teams"]
    return run(G13["teams"], C.Clone, seed)


def carried(seed):
    """Teams of both games play as in game 12, the rest as in game 13."""
    merged = dict(G13["teams"])
    merged.update({n: p for n, p in G12["teams"].items() if n in merged and n not in OURS})
    C.TEAMS = merged
    return run(merged, C.Clone, seed)


def ours(seed):
    C.TEAMS = G13["teams"]
    old_winner_rule()

    def make(i, name, seed):
        if name not in OURS:
            return C.Clone(i, name, seed)
        bot = STYLES[OURS[name]](i)
        bot.cfg.update(timing="open", jump_when_securing=False)
        return bot

    return run(G13["teams"], make, seed)


def main() -> None:
    real = {n: p["net_worth"] for n, p in G13["teams"].items()}
    shared = [n for n in G12["teams"] if n in real and n not in OURS]
    with Pool(8) as pool:
        for label, job, names in (("copies of game 13 itself (in sample)", mirror13, list(real)),
                                  (f"copies from game 12, {len(shared)} shared teams (held out)", carried, shared),
                                  ("our real bots among copies of game 13", ours, list(OURS))):
            rows = pool.map(job, range(100))
            print(f"\n{label}")
            sim = {n: st.median(r[n] for r in rows) for n in names}
            for n in sorted(names, key=lambda n: -real[n]):
                low, high = sorted(r[n] for r in rows)[10], sorted(r[n] for r in rows)[89]
                print(f"  {n:14} real {real[n]:10,}   sim median {sim[n]:11,.0f}   80% of games {low:11,.0f} .. {high:11,.0f}")
            if len(names) > 2:
                print(f"  rank correlation {C.spearman([real[n] for n in names], [sim[n] for n in names]):.2f}, "
                      f"median error {st.median(abs(sim[n] - real[n]) / max(1, real[n]) for n in names):.0%}")


if __name__ == "__main__":
    main()
