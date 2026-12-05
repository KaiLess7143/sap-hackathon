"""Stress test: rivals that pay what teams really paid (rivals/auctions.csv, Jerry's analysis).

Every rival gets, per store, a cap drawn from the real winning prices of stores of similar value and
answers every outbid up to it, in quarter-second steps. So a store costs about what it cost in the
practice games. (tune_es._play steps the auction by 1 s: bots that bid near the deadline then get one
bid each and good stores sell for 50, which flattered the earlier numbers.) Rivals then play like our
catalog, half of them like the Climber, i.e. strong.   PYTHONPATH=. python real_bidders.py [--games 200]"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
from multiprocessing import Pool
from pathlib import Path

from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.live_styles import Climber, Winner
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import QueueJumperT500
from bot.training.simulator.rules import GameRules

HERE = Path(__file__).parent
SALES = [(float(r["value"]), float(r["price"])) for r in csv.DictReader(open(HERE / "rivals" / "auctions.csv"))
         if r["price"] and r["winner_team"]]


def _paying(play_style):
    class Paying(play_style):
        def __init__(self, team_id: int, seed: int):
            super().__init__(team_id)
            self.rng, self.caps = random.Random(f"{seed}-{team_id}"), {}
            self.cfg.update(timing="open", step_frac=0.08, jump_when_securing=False)

        def _cap(self, engine, auction, owned, remaining):
            sid, team = auction.store_id, engine.teams[self.team_id]
            if len(team.owned_stores) >= 2:
                return 0, False
            if sid not in self.caps:
                worth = Winner._worth(engine, sid)
                near = sorted(SALES, key=lambda s: abs(s[0] - worth))[:12]
                self.caps[sid] = self.rng.choice(near)[1] * self.rng.uniform(0.6, 1.05)
            if not owned and len(remaining) <= 6:
                return int(team.balance * 0.9), True
            return int(min(self.caps[sid], team.balance - 5_000)), False

    return Paying


STRONG, WEAKER = _paying(Climber), _paying(QueueJumperT500)


def play(engine, bots) -> None:
    while engine.phase == AUCTION:
        requests = []
        for bot in bots:
            store, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store)
            if auction and amount is not None:
                requests.append((bot.team_id, auction.id, amount))
        engine.rng.shuffle(requests)
        for request in requests:
            engine.submit_bid(*request)
        engine.advance_auction(250)
    while engine.phase == PLAYING:
        order = list(bots)
        engine.rng.shuffle(order)
        for bot in order:
            bot.act_playing(engine)
        engine.step_tick()


def game(job):
    settings, seed = job
    rng = random.Random(seed)
    me = rng.randrange(20)
    engine = Engine(load_runtime_map(json.loads((HERE / "map.json").read_text())), list(range(20)),
                    starting_balance=100_000, playing_ticks=500, rng=random.Random(rng.getrandbits(32)),
                    rules=GameRules(auction_round_duration_ms=10_000))
    bots = [Winner(i) if i == me else (STRONG if i % 2 else WEAKER)(i, seed) for i in range(20)]
    bots[me].cfg.update(settings)
    play(engine, bots)
    worth = [engine.net_worth(i) for i in range(20)]
    mine = engine.teams[me].owned_stores
    value = sum(Winner._worth(engine, s) for s in mine)
    spent = sum(r.high_bid.amount for r in engine.auction_rounds.values() if r.high_bid and r.high_bid.team_id == me)
    return worth[me], 1 + sum(w > worth[me] for w in worth), len(mine), max(worth), value, spent


FAST = {"timing": "open", "jump_when_securing": False}
VARIANTS = {"current": dict(FAST),
            "top 0.25 anchor 0.7 second 0.3": dict(FAST, anchor_top=0.25, anchor_frac=0.7, second_frac=0.3),
            "top 0.25 anchor 0.7 second 0.45": dict(FAST, anchor_top=0.25, anchor_frac=0.7, second_frac=0.45),
            "top 0.25 anchor 0.75 second 0.3": dict(FAST, anchor_top=0.25, anchor_frac=0.75, second_frac=0.3),
            "top 0.25 anchor 0.75 second 0.45": dict(FAST, anchor_top=0.25, anchor_frac=0.75, second_frac=0.45),
            "top 0.25 anchor 0.8 second 0.3": dict(FAST, anchor_top=0.25, anchor_frac=0.8, second_frac=0.3),
            "top 0.25 anchor 0.8 second 0.45": dict(FAST, anchor_top=0.25, anchor_frac=0.8, second_frac=0.45),
            "top 0.35 anchor 0.7 second 0.3": dict(FAST, anchor_top=0.35, anchor_frac=0.7, second_frac=0.3),
            "top 0.35 anchor 0.7 second 0.45": dict(FAST, anchor_top=0.35, anchor_frac=0.7, second_frac=0.45),
            "top 0.35 anchor 0.75 second 0.3": dict(FAST, anchor_top=0.35, anchor_frac=0.75, second_frac=0.3),
            "top 0.35 anchor 0.75 second 0.45": dict(FAST, anchor_top=0.35, anchor_frac=0.75, second_frac=0.45),
            "top 0.35 anchor 0.8 second 0.3": dict(FAST, anchor_top=0.35, anchor_frac=0.8, second_frac=0.3),
            "top 0.35 anchor 0.8 second 0.45": dict(FAST, anchor_top=0.35, anchor_frac=0.8, second_frac=0.45),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--first-seed", type=int, default=990_000)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    with Pool(args.workers) as pool:
        for label, settings in VARIANTS.items():
            rows = pool.map(game, [(settings, args.first_seed + i) for i in range(args.games)])
            worth, rank, stores, top, value, spent = zip(*rows)
            print(f"{label:20} net {st.mean(worth):11,.0f} med {st.median(worth):11,.0f} >=3M "
                  f"{sum(w >= 3e6 for w in worth) / len(rows):4.0%} rank {st.mean(rank):4.1f} first {rank.count(1) / len(rows):4.0%} "
                  f"two stores {sum(s == 2 for s in stores) / len(rows):4.0%} game's best {st.mean(top):11,.0f} value {st.mean(value):3.0f} paid {st.mean(spent):6,.0f}", flush=True)


if __name__ == "__main__":
    main()
