"""Counterfactual router labels (design D2/D3).

python3 -m bot.training.tournament.playouts --experts rule:a,rule:b --games N --out DIR --workers 8

Game g: the agent seat (g mod 20) is played by the behavior expert experts[g mod K]; the 19 other
seats are the rule-bot roster, rotated by seed. At sampled agent decisions the whole game is
deep-copied (engine incl. its rng, and every bot), and for each expert k the rest of the game is
played with expert k in the agent seat; everything else is identical, so differences in final net
worth come from the agent seat only.

Expert instance per playout: the behavior expert's own (deep-copied, so any accumulated state
carries over) for k == behavior; a freshly constructed one for the other experts. A fresh stateful
expert (e.g. adaptive) starts without history, which slightly handicaps it mid-game; stateless or
observation-driven experts (the trained ones) are unaffected.

Sampling: every 5th playing decision (tick) and every `--auction-stride`th auction decision
(default 20). With 200 ticks and 240 auction steps, a stride of 5 in both phases would give 83%
auction states, and the spec needs >= 50% playing, so the auction phase is sampled less often
(12 auction vs 40 playing states per game, 23% auction).

Shards: DIR/shard-<game>.jsonl.gz, one JSON object per state with flat, tokens, token_mask, phase,
tick, agent seat, expert names, net_worths (K), qualified (K), behavior index, seed.
"""
from __future__ import annotations

import argparse
import gzip
import json
import time
from multiprocessing import Pool
from pathlib import Path

from bot.training import interface
from bot.training.simulator.engine import AUCTION
from bot.training.tournament.common import BACKGROUND_STYLES, TEAMS, Game, filter_specs, make_expert


def label_state(game: Game, agent: int, experts: list[str], behavior: int) -> tuple[list[int], list[bool]]:
    worths, qualified = [], []
    for k, spec in enumerate(experts):
        g = game.copy()
        if k != behavior:
            g.bots[agent] = make_expert(spec, agent)
        e = g.run()
        worths.append(e.net_worth(agent))
        qualified.append(e.classification(agent) is None)
    return worths, qualified


def rec(x):
    return [round(v, 5) for v in x]


def play_game(args) -> tuple[int, int]:
    experts, g_index, out, ticks, play_stride, auction_stride = args
    K = len(experts)
    agent, behavior = g_index % TEAMS, g_index % K
    roster = [f"rule:{s}" for s in BACKGROUND_STYLES]
    specs = [roster[(g_index + i) % len(roster)] for i in range(TEAMS)]
    specs[agent] = experts[behavior]
    game = Game(g_index, specs, playing_ticks=ticks)
    counts = {"AUCTION": 0, "PLAYING": 0}
    n = 0
    with gzip.open(Path(out) / f"shard-{g_index:05d}.jsonl.gz", "wt") as f:
        while not game.done:
            phase = game.engine.phase
            stride = auction_stride if phase == AUCTION else play_stride
            if counts[phase] % stride == 0:
                obs = interface.encode(game.engine, agent)
                worths, qualified = label_state(game, agent, experts, behavior)
                f.write(json.dumps({
                    "seed": g_index, "agent_seat": agent, "behavior": behavior, "experts": experts,
                    "phase": phase, "tick": game.engine.tick, "now_ms": game.engine.now_ms,
                    "flat": rec(obs.flat), "tokens": [rec(t) for t in obs.tokens], "token_mask": obs.token_mask,
                    "net_worths": worths, "qualified": qualified}, separators=(",", ":")) + "\n")
                n += 1
            counts[phase] += 1
            game.step()
    return g_index, n


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--experts", required=True)
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--first-game", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--ticks", type=int, default=200)
    ap.add_argument("--play-stride", type=int, default=5)
    ap.add_argument("--auction-stride", type=int, default=20)
    a = ap.parse_args(argv)
    experts = filter_specs(a.experts.split(","))
    if len(experts) < 2:
        ap.error("need at least two usable experts")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    tasks = [(experts, g, a.out, a.ticks, a.play_stride, a.auction_stride)
             for g in range(a.first_game, a.first_game + a.games)]
    t0 = time.time()
    if a.workers > 1:
        with Pool(a.workers) as pool:
            res = pool.map(play_game, tasks, chunksize=1)
    else:
        res = [play_game(t) for t in tasks]
    s = time.time() - t0
    states = sum(n for _, n in res)
    print(f"{states} states from {len(res)} games in {s:.1f}s ({states / s:.2f} states/s) -> {a.out}")


if __name__ == "__main__":
    main()
