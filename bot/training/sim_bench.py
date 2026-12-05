"""Torch-free sim speed bench: python -m bot.training.sim_bench --games 20 [--profile] [--out F.json]
Plays R5-datagen-style lobbies (20 rule bots, 50 ticks) and dumps final net worth per team per seed."""
import argparse
import json
import random
import time

from .simulator.rival_styles import STYLES
from .tournament.common import Game, breakdown

POOL = sorted(s for s in STYLES if s not in {"style_switcher", "zone_portfolio", "fast_adaptive"})


def run(seeds, ticks=50):
    out = {}
    for seed in seeds:
        rng = random.Random(seed)
        specs = [f"rule:{rng.choice(POOL)}" for _ in range(20)]
        e = Game(seed, specs, playing_ticks=ticks).run()
        out[seed] = [(r["net_worth"], r["rank"]) for r in breakdown(e)]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--profile", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    seeds = range(100, 100 + a.games)
    t = time.time()
    if a.profile:
        import cProfile, pstats
        pr = cProfile.Profile()
        res = pr.runcall(run, seeds)
        pstats.Stats(pr).sort_stats("tottime").print_stats(25)
    else:
        res = run(seeds)
    print(f"{a.games} games {time.time() - t:.2f}s")
    import hashlib
    print("DIGEST", hashlib.sha256(json.dumps(res, sort_keys=True).encode()).hexdigest()[:16])
    if a.out:
        json.dump(res, open(a.out, "w"))
