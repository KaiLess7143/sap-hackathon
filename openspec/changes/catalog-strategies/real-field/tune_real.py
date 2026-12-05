"""Cross-entropy search over the settings of the live-log bots.

    PYTHONPATH=. python tune_real.py --bot winner --ticks 500 --workers 8

One candidate in a 20-team game, with the realistic auction of real_bidders.play. Even seeds: rivals
paying the real auction prices (practice map). Odd seeds: our catalog bots answering every outbid, a
quarter of those games on random maps. Score: net worth / 3 million, -1 without a store. Every
candidate of a generation plays the same games; the result is compared with the untuned bot on games
never used in the search. Writes tuned/<bot>_<ticks>.json."""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import time
from multiprocessing import Pool
from pathlib import Path

import compare
import real_bidders as rb
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules

HERE = Path(__file__).parent
TEAMS = compare.TEAMS
EXTRA = ["champion", "rival_reader", "multi_supplier", "bargain_hunter", "queue_jumper", "margin_shield"]
RIVALS = compare.FIELD + EXTRA

SPACE = {  # name: (low, high, integer)
    "start_price": (0.45, 0.65, False), "under": (-0.2, 0.15, False), "over": (-0.05, 0.25, False),
    "target_rating": (3.0, 4.95, False), "harvest": (0.0, 1.0, False), "supply": (0.9, 1.2, False),
    "cushion": (0.2, 4.0, False), "premium": (0, 4, True), "headroom": (0.0, 0.2, False),
    "shade": (0.2, 0.9, False), "patience": (0.0, 2.0, False), "secure_frac": (0.3, 0.9, False),
    "reserve_frac": (0.0, 0.3, False), "max_bid_frac": (0.3, 1.0, False), "step_frac": (0.03, 0.4, False),
    "cheap_frac": (0.005, 0.06, False),
}
WINNER_ONLY = {"anchor_top": (0.08, 0.6, False), "anchor_frac": (0.25, 0.8, False),
               "second_frac": (0.1, 0.65, False), "late_rounds": (10, 38, True)}


def play(job: tuple) -> tuple[float, int, bool]:
    bot_name, settings, ticks, seed = job
    rng = random.Random(seed)
    names = [bot_name] + [RIVALS[i] for i in rng.sample(range(len(RIVALS)), TEAMS - 1)]
    seats = list(range(TEAMS))
    rng.shuffle(seats)
    order = [None] * TEAMS
    for name, seat in zip(names, seats):
        order[seat] = name
    paying = seed % 2 == 0
    game_map = (random_map(random.Random(f"tune-real-{seed}"), TEAMS) if seed % 8 == 1
                else load_runtime_map(json.loads((HERE / "map.json").read_text())))
    engine = Engine(game_map, list(range(TEAMS)), starting_balance=100_000, playing_ticks=ticks,
                    rng=random.Random(rng.getrandbits(32)), rules=GameRules(auction_round_duration_ms=10_000))
    me = seats[0]
    if paying:
        bots = [STYLES[bot_name](i) if i == me else (rb.STRONG if i % 2 else rb.WEAKER)(i, seed) for i in range(TEAMS)]
    else:
        bots = [STYLES[n](i) for i, n in enumerate(order)]
        for i, bot in enumerate(bots):
            if i != me and hasattr(bot, "cfg"):
                bot.cfg.update(timing="open", jump_when_securing=False)
    bots[me].cfg.update(timing="open", jump_when_securing=False)
    bots[me].cfg.update(settings)
    rb.play(engine, bots)
    worth = [engine.net_worth(i) for i in range(TEAMS)]
    store = bool(engine.teams[me].owned_stores)
    return (worth[me] / 3e6 if store else -1.0), worth[me], store


def decode(unit: dict, space: dict) -> dict:
    out = {}
    for name, x in unit.items():
        low, high, integer = space[name]
        value = low + min(1.0, max(0.0, x)) * (high - low)
        out[name] = round(value) if integer else round(value, 4)
    return out


def summary(rows: list) -> dict:
    score, worth, store = zip(*rows)
    return {"score": round(st.mean(score), 4), "net_worth": round(st.mean(worth)),
            "median": round(st.median(worth)), "with_store": round(st.mean(store), 4)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bot", default="winner")
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--generations", type=int, default=10)
    parser.add_argument("--population", type=int, default=24)
    parser.add_argument("--games", type=int, default=24)
    parser.add_argument("--validation", type=int, default=400)
    args = parser.parse_args()
    cfg = STYLES[args.bot](0).cfg
    space = {**SPACE, **(WINNER_ONLY if "anchor_frac" in cfg else {})}
    mean = {n: (min(h, max(l, cfg[n])) - l) / (h - l) for n, (l, h, _) in space.items()}
    spread = {n: 0.2 for n in space}
    rng = random.Random(f"{args.bot}-{args.ticks}")
    started = time.time()
    with Pool(args.workers) as pool:
        def run(candidates: list[dict], seeds: range) -> list[list]:
            jobs = [(args.bot, c, args.ticks, s) for c in candidates for s in seeds]
            rows = pool.map(play, jobs, chunksize=2)
            return [rows[i:i + len(seeds)] for i in range(0, len(rows), len(seeds))]

        for generation in range(args.generations):
            units = [dict(mean)] + [{n: rng.gauss(mean[n], spread[n]) for n in space}
                                    for _ in range(args.population - 1)]
            seeds = range(800_000 + generation * 1000, 800_000 + generation * 1000 + args.games)
            results = run([decode(u, space) for u in units], seeds)
            ranked = sorted(range(len(units)), key=lambda i: -st.mean(r[0] for r in results[i]))
            elite = [units[i] for i in ranked[:6]]
            for n in space:
                xs = [min(1.0, max(0.0, u[n])) for u in elite]
                mean[n] = st.mean(xs)
                spread[n] = max(0.04, st.pstdev(xs))
            print(f"{args.bot} {args.ticks}t gen {generation + 1}/{args.generations}: "
                  f"best {st.mean(r[0] for r in results[ranked[0]]):.3f} current {st.mean(r[0] for r in results[0]):.3f} "
                  f"({time.time() - started:.0f}s)", flush=True)
        tuned = decode(mean, space)
        seeds = range(900_000, 900_000 + args.validation)
        before, after = run([{}, tuned], seeds)
    diff = [a[0] - b[0] for a, b in zip(after, before)]
    low, half = st.mean(diff), 1.96 * st.stdev(diff) / math.sqrt(len(diff))
    report = {"bot": args.bot, "ticks": args.ticks, "tuned_settings": tuned, "untuned": summary(before),
              "tuned": summary(after), "score_diff": round(low, 4), "score_diff_ci95": round(half, 4),
              "better": low - half > 0}
    (HERE / "tuned").mkdir(exist_ok=True)
    (HERE / "tuned" / f"{args.bot}_{args.ticks}.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
