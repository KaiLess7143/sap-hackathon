"""One simulated rival per real team of a recorded game (profiles.json), and the check of the copy.

    python -I clones.py [--games 100]      # do 20 clones rank like the real 20 teams?

A clone bids what its team bid for stores of similar value (snipers only in the last moment), charges
what its team charged at that stage of the game and rating, and keeps as much stock as its team did."""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[4])]
from bot.training.simulator.engine import Engine  # noqa: E402
from bot.training.simulator.live_styles import Climber, Winner  # noqa: E402
from bot.training.simulator.map_loader import load_runtime_map  # noqa: E402
from bot.training.simulator.rules import GameRules  # noqa: E402
from profiles import bucket  # noqa: E402
from real_bidders import play  # noqa: E402

DATA = json.loads((HERE / "profiles.json").read_text())
TEAMS = DATA["teams"]
NAMES = list(TEAMS)


class Clone(Climber):
    def __init__(self, team_id: int, name: str, seed: int = 0):
        super().__init__(team_id)
        p = self.profile = TEAMS[name]
        self.rng = random.Random(f"{seed}-{team_id}-{name}")
        self.caps: dict[int, int] = {}
        lefts = [a["last_left"] for a in p["auction"] if a["bids"]]
        sniper = bool(lefts) and st.median(lefts) < 1.5
        steady = p["served_share"] >= 0.9
        self.cfg.update(
            timing="snipe" if sniper else "open", snipe_ms=750, jump_when_securing=sniper, step_frac=0.15,
            supply=1.0 if steady else 0.35 + 0.4 * p["served_share"],
            cushion=min(1.8, max(0.1, p["cover"] - 1)) if steady else 0.1,
            premium=int(round(p["premium"])), shield=True, endgame=True)
        # what the team had left after its stores: a copy never spends the cash it needs for stock
        self.reserve = max(5_000, 100_000 - sum(s["price"] for s in p["stores"]))
        self.noise = self.rng.uniform(0.93, 1.07)  # not the same prices in every game
        self.schedule = {}
        for key, ratio in p["price"].items():
            if ratio <= 1:  # a price above what anyone pays only says the shelf was empty
                stage, high = map(int, key.split(","))
                self.schedule[stage, high] = ratio

    def _cap(self, engine, auction, owned, remaining):
        team, sid = engine.teams[self.team_id], auction.store_id
        if len(owned) >= 2:
            return 0, False
        storeless = sum(not t.owned_stores for t in engine.teams.values())
        if not owned and len(remaining) <= min(3, storeless):
            return int(team.balance * 0.9), True
        if sid not in self.caps:
            values = sorted((Winner._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
            rank = values.index(Winner._worth(engine, sid)) / max(1, len(values) - 1)
            seen = [a for a in self.profile["auction"] if min(1, a["owned"]) == len(owned)] or self.profile["auction"]
            near = sorted(seen, key=lambda a: (abs(a["rank"] - rank), self.rng.random()))[:3]
            if near:
                seen_here = self.rng.choice(near)  # a round it won only shows the least it was willing to pay
                self.caps[sid] = int(seen_here["top"] * self.rng.uniform(1.0, 1.2) if seen_here["won"]
                                     else seen_here["top"] * self.rng.uniform(0.9, 1.1))
            else:
                self.caps[sid] = 0
        cap, real = self.caps[sid], self.profile["stores"]
        if len(remaining) <= 12 and len(owned) < len(real):  # still short of the stores the team ended with
            cap = max(cap, real[len(owned)]["price"], 4_000)
            return max(0, min(cap, team.balance - 5_000)), False
        return max(0, min(cap, team.balance - self.reserve)), self.cfg["jump_when_securing"]

    def _steady_supply(self, engine, sid, demand, price, reserved):
        usual = int(self.profile["duration"])
        if usual >= 30:
            return super()._steady_supply(engine, sid, demand, price, reserved)
        engine.max_duration_ticks = lambda: max(2, usual)  # a team that signs short contracts
        try:
            super()._steady_supply(engine, sid, demand, price, reserved)
        finally:
            del engine.max_duration_ticks

    def _price(self, engine, sid, customers):
        stage = bucket(int(engine.tick * 500 / engine.playing_ticks))
        high = int(engine.store_rating[sid] >= 4.5)
        for key in ((stage, high), (stage, 1 - high)):
            if key in self.schedule:
                ratio = self.schedule[key]
                break
        else:
            ratio = min(1.0, self.profile["price_all"])
        return max(math.ceil(engine._min_supplier_price * 1.1), round(ratio * self.noise * engine._reservation_price))


def new_engine(snapshot, seed, ticks=500, teams=20):
    return Engine(load_runtime_map(snapshot), list(range(teams)), starting_balance=100_000, playing_ticks=ticks,
                  rng=random.Random(seed), rules=GameRules(auction_round_duration_ms=10_000))


def mirror(seed):
    """The 20 clones on the map of their own game."""
    engine = new_engine(DATA["map"], seed)
    order = NAMES[:]
    random.Random(seed).shuffle(order)  # seats carry no meaning
    play(engine, [Clone(i, name, seed) for i, name in enumerate(order)])
    sales = sorted((r.high_bid.amount for r in engine.auction_rounds.values() if r.high_bid), reverse=True)
    return ({name: (engine.net_worth(i), len(engine.teams[i].owned_stores)) for i, name in enumerate(order)}, sales)


def spearman(a, b):
    def ranks(v):
        order = sorted(range(len(v)), key=v.__getitem__)
        out = [0] * len(v)
        for position, i in enumerate(order):
            out[i] = position
        return out
    return st.correlation(ranks(a), ranks(b))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with Pool(args.workers) as pool:
        rows = pool.map(mirror, range(args.games))
    real = [TEAMS[n]["net_worth"] for n in NAMES]
    sim = [st.median(r[0][n][0] for r in rows) for n in NAMES]
    for name, r, s in sorted(zip(NAMES, real, sim), key=lambda x: -x[1]):
        print(f"  {name:14} real {r:10,}   clone median {s:12,.0f}   stores {st.mean(x[0][name][1] for x in rows):.1f}")
    print(f"rank correlation {spearman(real, sim):.2f}; field total real {sum(real):,} sim {sum(sim):,.0f}")
    paid = sorted((s["price"] for t in TEAMS.values() for s in t["stores"]), reverse=True)
    print("auction prices, real vs clones (1st, 5th, 10th, 20th, 30th):")
    for k in (0, 4, 9, 19, 29):
        print(f"    {paid[k]:8,}  {st.median(r[1][k] for r in rows):10,.0f}")


if __name__ == "__main__":
    main()
