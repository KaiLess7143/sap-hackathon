"""Tune a catalog bot's parameter MLP by evolution strategies (openspec/changes/tune-strategy-bots).

    python -m bot.training.tune_es --bots two_store,queue_jumper --minutes 50 --workers 2 --hf-prefix tune/x

Phase A searches only the output biases (constant settings) with a diagonal
cross-entropy method; phase B (opt-in with --gen-b, it needs far more cores) runs
antithetic ES with Adam on all weights.
Fitness is measured on series of 3 different games against the same team names.
After tuning, the untuned bot, phase A and phase B are compared on unused seeds
and only a version that beats the untuned bot is written to bot/training/tuned/.
Each bot gets an equal share of --minutes. The time of the final validation is
estimated from the measured speed and kept aside, so a run ends with a result.
State is saved after every generation; rerunning the same command resumes. With
--hf-prefix the state is also kept on Hugging Face (needs HF_TOKEN).
"""
from __future__ import annotations

import argparse
import math
import os
import random
import shutil
import statistics
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from .interface import RivalMemory
from .param_mlp import STATE, ParamMLP, TunedBot, param_space
from .simulator.engine import AUCTION, PLAYING, Engine
from .simulator.map_gen import random_map
from .simulator.map_loader import load_map
from .simulator.rival_styles import CATALOG, STYLES
from .simulator.rules import GameRules

HELD_OUT = {"style_switcher", "zone_portfolio", "fast_adaptive"}  # evaluate-candidates
OLD_STYLES = ("strong", "adaptive", "high_bidder", "price_cutter", "supplier_hoarder", "multi_supplier",
              "sloppy", "dynamic_economist", "conservative_investor")
assert not HELD_OUT & set(OLD_STYLES) and not HELD_OUT & set(CATALOG)

LOBBY_SIZES, LOBBY_WEIGHTS = (8, 12, 16, 20, 24), (1, 1, 2, 4, 2)
CATALOG_SHARE = 0.6
PERTURBED = ("shade", "patience", "secure_frac", "reserve_frac", "price_offset", "buffer", "step_frac")
TUNED_DIR = Path(__file__).parent / "tuned"
HF_REPO = "UPBee/spicerush-moe"
# Seeds stay below 5000: evaluate-candidates owns 5000+ and 10000+.
TRAIN_SEEDS = range(100, 4000)
VALIDATION_SEEDS = range(4100, 4999)

_DEFAULT_MAP = None


# ---------------------------------------------------------------- one series

def _rival(spec: dict, team_id: int, tuned: dict):
    name = spec["style"]
    if name in tuned:
        net = ParamMLP(param_space(name))
        net.set(tuned[name])
        return TunedBot(name, team_id, net)
    bot = STYLES[name](team_id)
    for key, factor in spec.get("scale", {}).items():
        bot.cfg[key] = bot.cfg[key] * factor
    return bot


def _draw_style(rng: random.Random, me: str) -> dict:
    if rng.random() < CATALOG_SHARE:
        return {"style": rng.choice([n for n in CATALOG if n != me])}
    return {"style": rng.choice(OLD_STYLES)}


def _next_lobby(rng: random.Random, lobby: dict[str, dict], me: str, joined: int) -> tuple[dict, int]:
    """Between games of a series: some rivals adjust or switch strategy, some leave, some join."""
    result = {}
    for name, spec in lobby.items():
        roll = rng.random()
        if roll < 0.15:
            spec = _draw_style(rng, me)
        elif roll < 0.40 and spec["style"] in CATALOG:
            spec = {"style": spec["style"], "scale": {k: rng.uniform(0.8, 1.2) for k in PERTURBED}}
        result[name] = spec
    for name in rng.sample(sorted(result), int(len(result) * rng.uniform(0, 0.15))):
        del result[name]
    for _ in range(int(len(result) * rng.uniform(0, 0.15))):
        result[f"team{joined}"] = _draw_style(rng, me)
        joined += 1
    return result, joined


def _play(engine: Engine, bots: list) -> None:
    while engine.phase == AUCTION:
        requests = []
        for bot in bots:
            store, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store)
            if auction and amount is not None:
                requests.append((bot.team_id, auction.id, amount))
        engine.rng.shuffle(requests)  # arrival order stands in for network latency
        for request in requests:
            engine.submit_bid(*request)
        engine.advance_auction(1000)
    while engine.phase == PLAYING:
        order = list(bots)
        engine.rng.shuffle(order)
        for bot in order:
            bot.act_playing(engine)
        engine.step_tick()


def play_series(job: tuple) -> dict:
    """job = (bot name, weights or None, series seed, tuned rivals). Deterministic for a given job."""
    global _DEFAULT_MAP
    me, weights, seed, tuned = job
    if _DEFAULT_MAP is None:
        _DEFAULT_MAP = load_map()
    rng = random.Random(seed)
    size = rng.choices(LOBBY_SIZES, weights=LOBBY_WEIGHTS)[0]
    lobby = {f"team{i}": _draw_style(rng, me) for i in range(size - 1)}
    joined = size
    memory = RivalMemory()
    scores, worths, qualified = [], [], []
    for game in range(3):
        if game:
            lobby, joined = _next_lobby(rng, lobby, me, joined)
        teams = len(lobby) + 1
        game_map = _DEFAULT_MAP if rng.random() < 0.2 else random_map(rng, teams)
        seats = [*lobby, "me"]
        rng.shuffle(seats)
        mine = seats.index("me")
        engine = Engine(game_map, list(range(teams)), starting_balance=round(100_000 * rng.uniform(0.5, 1.5)),
                        playing_ticks=rng.randint(30, 250), rng=random.Random(rng.getrandbits(32)),
                        rules=GameRules(auction_round_duration_ms=10_000))
        if weights is None:
            focus = STYLES[me](mine)
        else:
            net = ParamMLP(param_space(me))
            net.set(weights)
            focus = TunedBot(me, mine, net)
        names = {i: name for i, name in enumerate(seats) if i != mine}
        focus.rival_memory, focus.rival_names = memory, names
        bots = [focus if i == mine else _rival(lobby[name], i, tuned) for i, name in enumerate(seats)]
        _play(engine, bots)
        worth = engine.net_worth(mine)
        has_store = bool(engine.teams[mine].owned_stores)
        others = [engine.net_worth(i) for i in range(teams) if i != mine]
        scores.append(sum(o < worth for o in others) / len(others) if has_store else -1.0)
        worths.append(worth)
        qualified.append(has_store)
        memory.record_game(engine, names)
    return {"score": statistics.mean(scores) + 0.5 * min(scores), "percentiles": scores,
            "net_worth": statistics.mean(worths), "qualified": statistics.mean(qualified)}


# ---------------------------------------------------------------- search

def _fitness(pool, bot: str, candidates: list, seeds: list[int], tuned: dict) -> np.ndarray:
    """Common random numbers: every candidate plays the same series."""
    jobs = [(bot, weights, seed, tuned) for weights in candidates for seed in seeds]
    results = pool.map(play_series, jobs, chunksize=1)
    return np.array([statistics.mean(r["score"] for r in results[i * len(seeds):(i + 1) * len(seeds)])
                     for i in range(len(candidates))])


def _seeds(generation: int, count: int) -> list[int]:
    return [TRAIN_SEEDS[(generation * count + i) % len(TRAIN_SEEDS)] for i in range(count)]


def _bias_slice(space) -> slice:
    """Position of the parameter biases inside the flat weight vector (they are before the h biases)."""
    size = ParamMLP(space).get().size
    return slice(size - len(space) - STATE, size - STATE)


class Mirror:
    """Copy of the outputs on Hugging Face, because a stopped Colab session loses its disk."""

    def __init__(self, prefix: str | None):
        self.prefix = prefix
        self.token = os.environ.get("HF_TOKEN")
        if prefix and not self.token:
            raise SystemExit("--hf-prefix needs HF_TOKEN in the environment")

    def pull(self, path: Path) -> None:
        if not self.prefix or path.exists():
            return
        from huggingface_hub import hf_hub_download
        from huggingface_hub.utils import EntryNotFoundError
        try:  # any other error stops the run, so a saved state is never overwritten by a fresh one
            got = hf_hub_download(HF_REPO, f"{self.prefix}/{path.name}", token=self.token)
        except EntryNotFoundError:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(got, path)

    def push(self, path: Path) -> None:
        if not self.prefix:
            return
        from huggingface_hub import HfApi
        try:
            HfApi(token=self.token).upload_file(path_or_fileobj=str(path), repo_id=HF_REPO,
                                                path_in_repo=f"{self.prefix}/{path.name}")
        except Exception as error:  # a failed upload must not kill the tuning
            print(f"warning: upload of {path.name} failed: {type(error).__name__}", flush=True)


def tune(pool, bot: str, args, tuned: dict, deadline: float, mirror: Mirror) -> None:
    space = param_space(bot)
    base = ParamMLP(space).get()
    biases = _bias_slice(space)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    checkpoint = out / f"{bot}.ckpt.npz"
    report = out / f"{bot}.md"
    mirror.pull(report)
    if report.exists():  # finished in an earlier session
        mirror.pull(TUNED_DIR / f"{bot}.json")
        print(f"{bot}: already validated, skipped", flush=True)
        return
    mirror.pull(checkpoint)
    state = dict(gen_a=0, gen_b=0, mean=np.zeros(len(space)), std=np.full(len(space), 0.25),
                 theta=base.copy(), m=np.zeros(base.size), v=np.zeros(base.size))
    if checkpoint.exists():
        with np.load(checkpoint) as saved:
            state.update({k: saved[k] for k in saved.files})
        state["gen_a"], state["gen_b"] = int(state["gen_a"]), int(state["gen_b"])
    rng = np.random.default_rng([len(bot), state["gen_a"], state["gen_b"]])  # no repeats after a resume
    start = time.time()
    a_end = start + (deadline - start) * 0.35 if args.gen_b else deadline
    versions = 3 if args.gen_b else 2
    pace = None  # measured seconds per series

    def fits(series: int, end: float) -> bool:
        """Is there time for `series` more series and still for the validation?"""
        if pace is None:  # nothing measured yet: always do one generation
            return True
        return time.time() + pace * series < end - 1.15 * pace * versions * args.validation

    def save() -> None:
        np.savez(checkpoint, **state)
        mirror.push(checkpoint)

    def with_biases(values):
        weights = base.copy()
        weights[biases] = values
        return weights

    while state["gen_b"] == 0 and state["gen_a"] < args.gen_a and fits(args.population * args.series, a_end):
        g = state["gen_a"]
        population = [state["mean"]] + [state["mean"] + state["std"] * rng.standard_normal(len(space))
                                        for _ in range(args.population - 1)]
        before = time.time()
        fitness = _fitness(pool, bot, [with_biases(p) for p in population], _seeds(g, args.series), tuned)
        pace = (time.time() - before) / (len(population) * args.series)
        elite = np.array([population[i] for i in np.argsort(fitness)[::-1][:max(2, args.population // 3)]])
        state["mean"] = elite.mean(axis=0)
        state["std"] = np.maximum(0.05, 0.5 * state["std"] + 0.5 * elite.std(axis=0))
        state["gen_a"] = g + 1
        state["theta"] = with_biases(state["mean"])
        save()
        print(f"{bot} A {g + 1}/{args.gen_a} best={fitness.max():.3f} current={fitness[0]:.3f}", flush=True)

    sigma, lr, beta1, beta2 = 0.03, 0.01, 0.9, 0.999
    while state["gen_b"] < args.gen_b and fits(2 * args.pairs * args.series, deadline):
        g = state["gen_b"]
        noise = rng.standard_normal((args.pairs, base.size))
        candidates = [state["theta"] + sign * sigma * n for n in noise for sign in (1, -1)]
        before = time.time()
        fitness = _fitness(pool, bot, candidates, _seeds(args.gen_a + g, args.series), tuned)
        pace = (time.time() - before) / (len(candidates) * args.series)
        ranks = np.empty(len(fitness))
        ranks[np.argsort(fitness)] = np.linspace(-0.5, 0.5, len(fitness))
        gradient = (ranks[0::2] - ranks[1::2]) @ noise / (args.pairs * sigma)
        state["m"] = beta1 * state["m"] + (1 - beta1) * gradient
        state["v"] = beta2 * state["v"] + (1 - beta2) * gradient ** 2
        step = (state["m"] / (1 - beta1 ** (g + 1))) / (np.sqrt(state["v"] / (1 - beta2 ** (g + 1))) + 1e-8)
        state["theta"] = state["theta"] + lr * step
        state["gen_b"] = g + 1
        save()
        print(f"{bot} B {g + 1}/{args.gen_b} mean={fitness.mean():.3f} best={fitness.max():.3f}", flush=True)

    exported = validate(pool, bot, args, tuned, with_biases(state["mean"]), state)
    if exported:
        mirror.push(exported)
    mirror.push(report)  # last: its presence marks the bot as done


def validate(pool, bot: str, args, tuned: dict, phase_a, state: dict) -> Path | None:
    """Untuned vs phase A vs phase B on unused series; export only a real improvement."""
    seeds = list(VALIDATION_SEEDS)[:args.validation]
    versions = {"untuned": None, "phase_a": phase_a}
    if state["gen_b"]:
        versions["phase_b"] = state["theta"]
    results = {name: pool.map(play_series, [(bot, w, s, tuned) for s in seeds], chunksize=1)
               for name, w in versions.items()}

    def paired(a: str, b: str) -> tuple[float, float]:
        diff = [x["score"] - y["score"] for x, y in zip(results[a], results[b])]
        return statistics.mean(diff), 1.96 * statistics.stdev(diff) / math.sqrt(len(diff))

    best = "untuned"
    if paired("phase_a", "untuned")[0] > paired("phase_a", "untuned")[1]:
        best = "phase_a"
    if state["gen_b"] and paired("phase_b", best)[0] > paired("phase_b", best)[1]:
        best = "phase_b"

    lines = [f"# {bot}: {state['gen_a']} generations of A, {state['gen_b']} of B, {len(seeds)} validation series", "",
             "| version | series score | mean percentile | no-store rate | mean net worth | vs untuned ± 95% |",
             "|---|---|---|---|---|---|"]
    for name, rows in results.items():
        diff, half = paired(name, "untuned") if name != "untuned" else (0.0, 0.0)
        lines.append(f"| {name} | {statistics.mean(r['score'] for r in rows):.3f} "
                     f"| {statistics.mean(p for r in rows for p in r['percentiles']):.3f} "
                     f"| {1 - statistics.mean(r['qualified'] for r in rows):.1%} "
                     f"| {statistics.mean(r['net_worth'] for r in rows):,.0f} | {diff:+.3f} ± {half:.3f} |")
    lines += ["", f"Exported: {best}", ""]
    report = "\n".join(lines)
    (Path(args.out) / f"{bot}.md").write_text(report)
    print(report, flush=True)
    if best != "untuned":
        TUNED_DIR.mkdir(exist_ok=True)
        net = ParamMLP(param_space(bot))
        net.set(versions[best])
        net.save(TUNED_DIR / f"{bot}.json", bot, {"phase": best})
        return TUNED_DIR / f"{bot}.json"
    return None


def load_tuned(directory) -> dict[str, np.ndarray]:
    tuned = {}
    for path in sorted(Path(directory).glob("*.json")):
        net, name = ParamMLP.load(path)
        tuned[name] = net.get()
    return tuned


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bots", default="two_store")
    parser.add_argument("--gen-a", type=int, default=30)
    parser.add_argument("--gen-b", type=int, default=0, help="0 turns phase B off")
    parser.add_argument("--population", type=int, default=12, help="phase A candidates")
    parser.add_argument("--pairs", type=int, default=24, help="phase B antithetic pairs")
    parser.add_argument("--series", type=int, default=4, help="series of 3 games per candidate")
    parser.add_argument("--validation", type=int, default=100, help="series")
    parser.add_argument("--minutes", type=float, default=50, help="total wall time, split between the bots")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--opponents", help="directory of tuned rivals (round 2); default: all untuned")
    parser.add_argument("--out", default="openspec/changes/tune-strategy-bots/results/round1")
    parser.add_argument("--hf-prefix", help="keep checkpoints and results under this path on Hugging Face")
    args = parser.parse_args()
    bots = args.bots.split(",")
    unknown = set(bots) - set(CATALOG)
    if unknown:
        parser.error(f"not catalog bots: {sorted(unknown)}")
    tuned = load_tuned(args.opponents) if args.opponents else {}
    mirror = Mirror(args.hf_prefix)
    TUNED_DIR.mkdir(exist_ok=True)  # collected by the run request even if nothing is exported
    end = time.time() + args.minutes * 60
    with Pool(args.workers) as pool:
        for index, bot in enumerate(bots):
            deadline = time.time() + max(0.0, end - time.time()) / (len(bots) - index)
            tune(pool, bot, args, {k: v for k, v in tuned.items() if k != bot}, deadline, mirror)


if __name__ == "__main__":
    main()
