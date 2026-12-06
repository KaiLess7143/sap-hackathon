"""Bots that learn to move their own settings and thresholds with the game (policy search).

    python -I adaptive.py train --bot winner --mode constant    # settings that are the same in every game
    python -I adaptive.py train --bot winner --mode auction     # + auction thresholds that follow the game
    python -I adaptive.py train --bot winner --mode price       # + price and supply that follow the game
    python -I adaptive.py train --bot winner --mode all
    python -I adaptive.py compare                                # every saved policy on unused games

A policy is: setting = base + weights . features, in the allowed range of the setting. The features are
public: stores per team, how much the best store stands out, share of two-zone stores, what stores have
sold for so far, size of our stores, rivals' rating against ours, game progress. The weights are learned
by cross-entropy policy search (a gradient-free form of reinforcement learning) on the fields of
fields.py. All weights zero = a constant bot. Writes results/policy_<bot>_<mode>.json; applies nothing."""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import sys
import time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
from bot.training.simulator.live_styles import Winner  # noqa: E402
from bot.training.simulator.rival_styles import STYLES  # noqa: E402
import calibrated  # noqa: E402
import fields as F  # noqa: E402
from tune_real import SPACE, WINNER_ONLY, decode  # noqa: E402

BOUNDS = {**SPACE, **WINNER_ONLY,
          "anchor_frac": (0.25, 0.95, False), "target_rating": (1.0, 4.95, False),
          "under": (-0.4, 0.15, False), "over": (-0.05, 0.4, False)}
ADAPTED = {"constant": [],
           "auction": ["anchor_frac", "anchor_top", "second_frac", "late_rounds", "shade", "reserve_frac"],
           "price": ["under", "over", "target_rating", "harvest", "supply", "cushion"]}
ADAPTED["all"] = ADAPTED["auction"] + ADAPTED["price"]
FEATURES = 7
STRESS = {"rich": 1.4, "poor": 0.6}  # auction prices scaled; never used in training


def game_features(engine, team_id, cache) -> list[float]:
    if "map" not in cache:
        stores = [s for s in engine.map.stores if s.zone_ids]
        worth = {s.id: Winner._worth(engine, s.id) for s in stores}
        values = sorted(worth.values())
        cache["map"] = [len(stores) / len(engine.teams) - 2.0, values[-1] / values[len(values) // 2] - 2.0,
                        3 * (sum(len(s.zone_ids) > 1 for s in stores) / len(stores) - 0.3)]
        cache["worth"], cache["mean"] = worth, st.mean(values)
    open_ids = {r.id for r in engine.open_rounds}
    paid = [r.high_bid.amount / engine.starting_balance for r in engine.auction_rounds.values()
            if r.high_bid and r.id not in open_ids]
    mine = engine.teams[team_id].owned_stores
    size = st.mean(cache["worth"][s] for s in mine) / cache["mean"] - 1 if mine else 0.0
    gaps = [engine.store_rating[s] - engine.store_rating[own]
            for own in mine for z in engine.map.stores[own].zone_ids for s in engine.map.zones[z].store_ids
            if engine.store_owner[s] not in (-1, team_id)]
    out = cache["map"] + [3 * (st.mean(paid) - 0.3) if len(paid) >= 3 else 0.0, size,
                          st.mean(gaps) / 2 if gaps else 0.0, engine.tick / engine.playing_ticks - 0.5]
    return [max(-2.0, min(2.0, x)) for x in out]


def settings_for(policy: dict, features: list[float]) -> dict:
    unit = dict(policy["base"])
    for name, weights in policy.get("weights", {}).items():
        unit[name] = unit[name] + sum(w * f for w, f in zip(weights, features))
    return decode(unit, BOUNDS)


def make_adaptive(name: str, seat: int, policy: dict):
    bot = STYLES[name](seat)
    bot.cfg.update(timing="open", jump_when_securing=False)
    cache: dict = {}
    decide, act = bot.decide_auction, bot.act_playing

    def refresh(engine):
        bot.cfg.update(settings_for(policy, game_features(engine, seat, cache)))

    def decide_auction(engine):
        refresh(engine)
        return decide(engine)

    def act_playing(engine):
        if engine.tick % 5 == 0:
            refresh(engine)
        act(engine)

    bot.decide_auction, bot.act_playing = decide_auction, act_playing
    return bot


_plain = F.candidate


def candidate(name, seat, seed, settings):
    return make_adaptive(name, seat, settings) if "base" in settings else _plain(name, seat, seed, settings)


F.candidate = candidate


def score(job):
    field, bot, seed, policy = job
    scale = STRESS.get(field, 1.0)
    market, play = calibrated.Market.caps_for, F.play
    holder = {}

    def keep(engine, bots):
        holder["engine"] = engine
        play(engine, bots)

    def scaled(self, engine, sid, rivals):
        return {team: int(cap * scale) for team, cap in market(self, engine, sid, rivals).items()}

    F.play, calibrated.Market.caps_for = keep, scaled
    try:
        worth, rank, stores = F.game(("calibrated" if field in STRESS else field, bot, seed, policy))
    finally:
        F.play, calibrated.Market.caps_for = play, market
    mean = st.mean(holder["engine"].net_worth(i) for i in range(20))
    return (worth / max(1.0, mean) if stores else -1.0), worth, rank


def base_unit(bot: str) -> dict:
    cfg = STYLES[bot](0).cfg
    return {n: (min(h, max(l, cfg[n])) - l) / (h - l) for n, (l, h, _) in BOUNDS.items() if n in cfg}


def train(args) -> None:
    saved = HERE / "results" / f"policy_{args.bot}_constant.json"
    base = json.loads(saved.read_text())["policy"]["base"] if args.mode != "constant" else base_unit(args.bot)
    adapted = [n for n in ADAPTED[args.mode] if n in base]
    mean = {("base", n): x for n, x in base.items()} | {("w", n, i): 0.0 for n in adapted for i in range(FEATURES)}
    spread = {k: 0.2 if k[0] == "base" else 0.12 for k in mean}
    if args.mode != "constant":
        spread = {k: 0.06 if k[0] == "base" else v for k, v in spread.items()}  # the base is already searched

    def policy(vector):
        return {"base": {n: vector["base", n] for n in base},
                "weights": {n: [vector["w", n, i] for i in range(FEATURES)] for n in adapted}}

    rng, started = random.Random(f"adaptive-{args.bot}-{args.mode}"), time.time()
    with Pool(args.workers) as pool:
        for generation in range(args.generations):
            vectors = [dict(mean)] + [{k: rng.gauss(mean[k], spread[k]) for k in mean}
                                      for _ in range(args.population - 1)]
            first = 840_000 + 1000 * generation
            jobs = [(f, args.bot, first + i, policy(v)) for v in vectors for f in F.FIELDS for i in range(args.games)]
            rows = pool.map(score, jobs, chunksize=4)
            size = len(F.FIELDS) * args.games
            means = [st.mean(r[0] for r in rows[i:i + size]) for i in range(0, len(rows), size)]
            ranked = sorted(range(len(vectors)), key=lambda i: -means[i])
            elite = [vectors[i] for i in ranked[:max(6, args.population // 4)]]
            floor = max(0.02, 0.06 * (1 - generation / args.generations))
            for k in mean:
                xs = [v[k] for v in elite]
                mean[k], spread[k] = st.mean(xs), max(floor, st.pstdev(xs))
            print(f"{args.bot} {args.mode} gen {generation + 1}/{args.generations}: best {means[ranked[0]]:.3f} "
                  f"center {means[0]:.3f} ({time.time() - started:.0f}s)", flush=True)
            (HERE / "results").mkdir(exist_ok=True)
            (HERE / "results" / f"policy_{args.bot}_{args.mode}.json").write_text(json.dumps(
                {"bot": args.bot, "mode": args.mode, "generations": generation + 1, "policy": policy(mean)}) + "\n")


def compare(args) -> None:
    entries = [(f"{bot} (now)", bot, {}) for bot in ("winner", "climber")]
    for path in sorted((HERE / "results").glob("policy_*.json")):
        data = json.loads(path.read_text())
        entries.append((f"{data['bot']} {data['mode']}", data["bot"], data["policy"]))
    fields = list(F.FIELDS) + list(STRESS)
    print(f"{'policy':22}" + "".join(f"| {f:^17}" for f in fields) + "| mean score | mean rank")
    with Pool(args.workers) as pool:
        for label, bot, policy in entries:
            cells, scores, ranks = [], [], []
            for field in fields:
                rows = pool.map(score, [(field, bot, 960_000 + i, policy) for i in range(args.validation)], chunksize=4)
                s, worth, rank = (st.mean(x) for x in zip(*rows))
                cells.append(f"| {worth / 1e6:5.2f}M rank {rank:4.1f} ")
                scores.append(s)
                ranks.append(rank)
            print(f"{label:22}" + "".join(cells) + f"| {st.mean(scores):10.3f} | {st.mean(ranks):5.2f}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("train", "compare"))
    parser.add_argument("--bot", default="winner")
    parser.add_argument("--mode", default="constant", choices=list(ADAPTED))
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--generations", type=int, default=20)
    parser.add_argument("--population", type=int, default=32)
    parser.add_argument("--games", type=int, default=6, help="per field and candidate")
    parser.add_argument("--validation", type=int, default=200, help="per field")
    args = parser.parse_args()
    (train if args.command == "train" else compare)(args)


if __name__ == "__main__":
    main()
