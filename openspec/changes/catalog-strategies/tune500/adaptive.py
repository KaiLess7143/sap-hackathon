"""An attention head that changes a bot's settings and strategy switches during the game.

    PYTHONPATH=. python openspec/changes/catalog-strategies/tune500/adaptive.py --bots queue_jumper --workers 10

It starts from the constant settings found by tune500.py. One attention head reads
one token per rival (public data only), the query is the bot's own situation, and a
small layer outputs offsets for the numeric settings plus the strategy switches
(timing, store selection, who counts as demand, jumping, securing the second store).
With zero output weights it plays exactly like the constant version, so training can
be compared with it directly. It is deterministic: the same state gives the same
settings. Weights are trained by antithetic evolution strategies, then three versions
play the same unused games: untuned, constant, adaptive.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import tune500 as base
from bot.training.rival_memory_features import FEATURE_COUNT, features
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tune_es import _play

TOKEN, D, HIDDEN = 8, 6, 12
UPDATE_EVERY = 5  # playing ticks between two decisions of the head
REACH = 0.5  # how far (share of the allowed range) the head may move a setting
SWITCH_GAIN = 4.0  # without it the training noise could almost never flip a strategy switch
SWITCHES = {"timing": ("snipe", "open"), "selection": ("marginal", "monopoly", "bigzone"),
            "dnq": ("all", "strong", "none"), "jump_when_securing": (False, True), "secure2": (False, True)}
OUT = Path(__file__).parent / "results" / "adaptive"
_DEFAULT_MAP = None


def rival_tokens(engine: Engine, team_id: int) -> np.ndarray:
    """One row of public facts per rival; no ids."""
    me, start = engine.teams[team_id], max(1, engine.starting_balance)
    zones = {z for s in me.owned_stores for z in engine.map.stores[s].zone_ids}
    rows = []
    for i, team in engine.teams.items():
        if i == team_id:
            continue
        bids = engine.public_memory.bids.get(i, ())
        stores = list(team.owned_stores)
        rows.append([
            len(stores) / 2,
            min(1.0, max(bids, default=0) / start),
            min(1.0, len(bids) / 10),
            st.mean(engine.store_rating[s] for s in stores) / engine.rules.max_rating if stores else 0.0,
            float(any(z in zones for s in stores for z in engine.map.stores[s].zone_ids)),
            st.mean((engine.store_price[s] or 0) for s in stores) / engine._reservation_price if stores else 0.0,
            min(3.0, team.total_revenue / max(1, me.total_revenue)) / 3,
            min(3.0, team.balance / start) / 3,
        ])
    return np.asarray(rows, dtype=float)


class Head:
    def __init__(self, space, weights=None):
        self.space = space
        self.outputs = len(space) + sum(len(v) for v in SWITCHES.values())
        rng = np.random.default_rng(0)
        self.shapes = [(D, FEATURE_COUNT), (D, TOKEN), (D, TOKEN), (HIDDEN, FEATURE_COUNT + D), (HIDDEN,),
                       (self.outputs, HIDDEN), (self.outputs,)]
        initial = [rng.normal(0, 0.3, s) for s in self.shapes[:4]] + [np.zeros(s) for s in self.shapes[4:]]
        self.flat = np.concatenate([a.ravel() for a in initial]) if weights is None else np.asarray(weights, float)
        parts, offset = [], 0
        for shape in self.shapes:
            size = int(np.prod(shape))
            parts.append(self.flat[offset:offset + size].reshape(shape))
            offset += size
        self.wq, self.wk, self.wv, self.w1, self.b1, self.w2, self.b2 = parts

    def settings(self, constant: dict, x: np.ndarray, tokens: np.ndarray) -> dict:
        context = np.zeros(D)
        if len(tokens):
            logits = (tokens @ self.wk.T) @ (self.wq @ x) / math.sqrt(D)
            attention = np.exp(logits - logits.max())
            context = (attention / attention.sum()) @ (tokens @ self.wv.T)
        hidden = np.tanh(self.w1 @ np.concatenate([x, context]) + self.b1)
        out = self.w2 @ hidden + self.b2
        result = {}
        for p, z in zip(self.space, out):
            value = constant.get(p.name, p.default) + REACH * (p.high - p.low) * math.tanh(z)
            value = min(p.high, max(p.low, value))
            result[p.name] = int(round(value)) if p.integer else value
        offset = len(self.space)
        for name, choices in SWITCHES.items():
            scores = SWITCH_GAIN * out[offset:offset + len(choices)]
            scores[choices.index(constant["_switch"][name])] += 1.0  # keep the current one unless clearly beaten
            result[name] = choices[int(np.argmax(scores))]
            offset += len(choices)
        return result


class AdaptiveBot:
    def __init__(self, name: str, team_id: int, constant: dict, head: Head):
        self.bot = STYLES[name](team_id)
        self.bot.cfg.update(constant)
        self.team_id, self.head = team_id, head
        self.constant = {**constant, "_switch": {k: self.bot.cfg[k] for k in SWITCHES}}
        self.used: Counter = Counter()  # how often each switch value was chosen
        self.sums: Counter = Counter()  # sum of each numeric setting
        self.updates = 0
        self._next_tick = 0

    def _update(self, engine) -> None:
        values = self.head.settings(self.constant, np.asarray(features(engine, self.team_id)),
                                    rival_tokens(engine, self.team_id))
        self.bot.cfg.update(values)
        self.updates += 1
        for key, value in values.items():
            if key in SWITCHES:
                self.used[f"{key}={value}"] += 1
            else:
                self.sums[key] += value

    def decide_auction(self, engine):
        self._update(engine)
        return self.bot.decide_auction(engine)

    def act_playing(self, engine) -> None:
        if engine.tick >= self._next_tick:
            self._next_tick = engine.tick + UPDATE_EVERY
            self._update(engine)
        self.bot.act_playing(engine)


def play(job: tuple) -> tuple:
    """job = (bot, version, weights, seed, constants of all tuned bots, record behaviour)."""
    global _DEFAULT_MAP
    name, version, weights, seed, constants, record = job
    if _DEFAULT_MAP is None:
        _DEFAULT_MAP = load_map()
    rng = random.Random(seed)
    default = seed % 2 == 0
    game_map = _DEFAULT_MAP if default else random_map(rng, base.TEAMS)
    others = rng.sample([n for n in base.POOL if n != name], base.TEAMS - 1)
    copies = rng.choice((0, 0, 4, 9))
    others[:copies] = [name] * copies
    trained = [rng.random() < 0.5 for _ in others]  # half of the rivals that have tuned settings use them
    seats = [*zip(others, trained), ("me", False)]
    rng.shuffle(seats)
    mine = [s for s, _ in seats].index("me")
    engine = Engine(game_map, list(range(base.TEAMS)), starting_balance=100_000, playing_ticks=base.TICKS,
                    rng=random.Random(rng.getrandbits(32)), rules=GameRules(auction_round_duration_ms=10_000))
    bots = []
    for i, (style, use_tuned) in enumerate(seats):
        if i == mine:
            if version == "adaptive":
                me = AdaptiveBot(name, i, constants[name], Head(base.space_for(name), weights))
            else:
                me = STYLES[name](i)
                if version == "constant":
                    me.cfg.update(constants[name])
            bots.append(me)
        else:
            bot = STYLES[style](i)
            if use_tuned and style in constants:
                bot.cfg.update(constants[style])
            bots.append(bot)
    _play(engine, bots)
    worth = engine.net_worth(mine)
    has_store = bool(engine.teams[mine].owned_stores)
    score = (sum(engine.net_worth(i) < worth for i in range(base.TEAMS) if i != mine) / (base.TEAMS - 1)
             if has_store else -1.0)
    behaviour = (dict(me.used), dict(me.sums), me.updates) if record and version == "adaptive" else None
    return score, worth, has_store, default, behaviour


def behaviour_report(space, constant: dict, rows: list) -> str:
    used, sums, updates = Counter(), Counter(), 0
    for row in rows:
        if row[4]:
            used.update(row[4][0])
            sums.update(row[4][1])
            updates += row[4][2]
    lines = ["  --- what the head does (average over games; constant -> adaptive) ---"]
    for p in space:
        average = sums[p.name] / max(1, updates)
        fixed = constant.get(p.name, p.default)
        mark = "  up" if average > fixed + 0.02 * (p.high - p.low) else "  down" if average < fixed - 0.02 * (p.high - p.low) else ""
        lines.append(f"  {p.name:<14} {fixed:>8.3g} -> {average:>8.3g}{mark}")
    for name, choices in SWITCHES.items():
        shares = ", ".join(f"{c} {used[f'{name}={c}'] / max(1, updates):.0%}" for c in choices)
        lines.append(f"  {name:<18} {shares}")
    return "\n".join(lines)


def train(pool, name: str, constants: dict, args) -> None:
    space = base.space_for(name)
    theta = Head(space).flat.copy()
    constant = {**constants[name]}
    m, v = np.zeros_like(theta), np.zeros_like(theta)
    rng = np.random.default_rng(len(name))
    sigma, lr, beta1, beta2 = 0.08, 0.03, 0.9, 0.999
    started, g, history = time.time(), 0, []
    shown = {**constant, "_switch": {k: {**STYLES[name](0).cfg, **constant}[k] for k in SWITCHES}}
    print(f"\n=== {name}: attention head with {theta.size} weights, {args.minutes:g} min of training", flush=True)
    while g == 0 or time.time() - started < args.minutes * 60:
        noise = rng.standard_normal((args.pairs, theta.size))
        candidates = [theta + sign * sigma * n for n in noise for sign in (1, -1)]
        seeds = range(g * args.games, (g + 1) * args.games)  # same games for every candidate
        began = time.time()
        jobs = [(name, "adaptive", w, s, constants, False) for w in candidates for s in seeds]
        jobs += [(name, "adaptive", theta, s, constants, True) for s in seeds]
        jobs += [(name, "constant", None, s, constants, False) for s in seeds]
        rows = pool.map(play, jobs, chunksize=2)
        fitness = np.array([st.mean(r[0] for r in rows[i * args.games:(i + 1) * args.games])
                            for i in range(len(candidates))])
        current = rows[len(candidates) * args.games:(len(candidates) + 1) * args.games]
        fixed = rows[-args.games:]
        ranks = np.empty(len(fitness))
        ranks[np.argsort(fitness)] = np.linspace(-0.5, 0.5, len(fitness))
        gradient = (ranks[0::2] - ranks[1::2]) @ noise / (args.pairs * sigma)
        m = beta1 * m + (1 - beta1) * gradient
        v = beta2 * v + (1 - beta2) * gradient ** 2
        theta = theta + lr * (m / (1 - beta1 ** (g + 1))) / (np.sqrt(v / (1 - beta2 ** (g + 1))) + 1e-8)
        g += 1
        a, c = st.mean(r[0] for r in current), st.mean(r[0] for r in fixed)
        history.append({"generation": g, "adaptive": round(a, 4), "constant": round(c, 4), "best": round(float(fitness.max()), 4)})
        print(f"{name} generation {g}: adaptive {a:+.3f} vs constant {c:+.3f} on the same games "
              f"(diff {a - c:+.3f}), best candidate {fitness.max():+.3f}, {time.time() - began:.0f}s, "
              f"{max(0.0, args.minutes - (time.time() - started) / 60):.0f} min left", flush=True)
        print(behaviour_report(space, shown, current), flush=True)

    seeds = range(200_000, 200_000 + args.validation)  # unused by tune500 and by this training
    print(f"  validation on {args.validation} unused games: untuned, constant, adaptive", flush=True)
    results = {version: pool.map(play, [(name, version, theta if version == "adaptive" else None, s, constants,
                                         version == "adaptive") for s in seeds], chunksize=2)
               for version in ("untuned", "constant", "adaptive")}

    def paired(a: str, b: str, index: int) -> list:
        diff = [x[index] - y[index] for x, y in zip(results[a], results[b])]
        return [round(st.mean(diff), 4), round(1.96 * st.stdev(diff) / math.sqrt(len(diff)), 4)]

    report = {"bot": name, "generations": g, "minutes": round((time.time() - started) / 60, 1),
              "versions": {k: base.summary(r) for k, r in results.items()},
              "adaptive_minus_constant_score": paired("adaptive", "constant", 0),
              "adaptive_minus_constant_net_worth": paired("adaptive", "constant", 1),
              "constant_minus_untuned_score": paired("constant", "untuned", 0),
              "history": history, "weights": [round(float(w), 5) for w in theta]}
    mean, half = report["adaptive_minus_constant_score"]
    report["adaptive_better"] = mean > half
    (OUT / f"{name}.json").write_text(json.dumps(report, separators=(",", ":")))
    print(behaviour_report(space, shown, results["adaptive"]), flush=True)
    print(f"\n=== {name} RESULT on unused games ===", flush=True)
    for version, row in report["versions"].items():
        print(f"  {version:<9} score {row['score']:+.3f}  net worth {row['net_worth']:>11,}  with store {row['with_store']:.0%}")
    print(f"  adaptive - constant: {mean:+.3f} +/- {half:.3f} -> "
          f"{'ADAPTIVE IS BETTER' if report['adaptive_better'] else 'not proven better than the constant settings'}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bots", default="queue_jumper,sniper")
    parser.add_argument("--minutes", type=float, default=30, help="training time per bot")
    parser.add_argument("--pairs", type=int, default=24)
    parser.add_argument("--games", type=int, default=16, help="per candidate and generation")
    parser.add_argument("--validation", type=int, default=400)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", help="results folder; default: results/adaptive/")
    args = parser.parse_args()
    global OUT
    OUT = Path(args.out) if args.out else OUT
    OUT.mkdir(parents=True, exist_ok=True)
    constants = {p.stem: json.loads(p.read_text())["tuned_settings"] for p in base.OUT.glob("*.json")}
    missing = [n for n in args.bots.split(",") if n not in constants]
    if missing:
        parser.error(f"run tune500.py first for: {missing}")
    with Pool(args.workers) as pool:
        for name in args.bots.split(","):
            train(pool, name, constants, args)


if __name__ == "__main__":
    main()
