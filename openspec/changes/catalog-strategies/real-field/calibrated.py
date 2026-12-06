"""A field whose auction pays what real games paid, including stores nobody wants.

In real_bidders.py every rival gets its own price for every store, drawn from real *winning* prices.
The winning price is already the highest of all bidders, so the top of twenty such draws is far above
reality and no store ever stays cheap. Here the field has, per store, one market price drawn from real
sales of stores with a similar rank in their map, and only as many rivals as it takes to produce it:
two (the second one just under) or one (a store only one team ever led). Some rounds get no rival bid.

    PYTHONPATH=. python calibrated.py [--games 200]     # real vs simulated prices, then our bots
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics as st
from multiprocessing import Pool
from pathlib import Path

from bot.training.simulator.engine import Engine
from bot.training.simulator.live_styles import Climber, Winner
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import QueueJumperT500, STYLES
from bot.training.simulator.rules import GameRules
from real_bidders import play

HERE = Path(__file__).parent
SALES = [(float(r["rank"]), int(r["price"]), int(r["leaders"]))
         for r in csv.DictReader(open(HERE / "real_sales.csv"))]
MAPS = json.loads((HERE / "real_maps.json").read_text())
UNSOLD = 0.07  # share of the 40 rounds of a full real game that ended without a bid


class Market:
    """What the field is willing to pay for each store of one game (shared by all rivals)."""

    def __init__(self, seed: int):
        self.rng, self.caps = random.Random(f"market-{seed}"), {}

    def caps_for(self, engine: Engine, sid: int, rivals: list[int]) -> dict[int, int]:
        if sid not in self.caps:
            self.caps[sid] = {}
            if self.rng.random() >= UNSOLD:
                values = sorted((Winner._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
                rank = values.index(Winner._worth(engine, sid)) / max(1, len(values) - 1)
                near = sorted(SALES, key=lambda s: (abs(s[0] - rank), self.rng.random()))[:15]
                _, price, leaders = self.rng.choice(near)
                free = [i for i in rivals if len(engine.teams[i].owned_stores) < 2]
                able = [i for i in free if engine.teams[i].balance - 1000 >= price] or free
                # teams without a store are keener than teams looking for a second one
                able.sort(key=lambda i: self.rng.random() * (3 if not engine.teams[i].owned_stores else 1), reverse=True)
                for position, team in enumerate(able[:1 if leaders == 1 else 2]):
                    self.caps[sid][team] = price if position == 0 else max(1, int(price * 0.97))
        return self.caps[sid]


def _rival(play_style):
    class Rival(play_style):
        def __init__(self, team_id: int, market: Market, rivals: list[int]):
            super().__init__(team_id)
            self.market, self.rivals = market, rivals
            self.cfg.update(timing="open", step_frac=0.08, jump_when_securing=False)

        def _cap(self, engine, auction, owned, remaining):
            team = engine.teams[self.team_id]
            if len(team.owned_stores) >= 2:
                return 0, False
            storeless = sum(not engine.teams[i].owned_stores for i in self.rivals)
            if not owned and len(remaining) <= min(3, storeless):  # a store is needed to be ranked
                return int(team.balance * 0.9), True
            cap = self.market.caps_for(engine, auction.store_id, self.rivals).get(self.team_id, 0)
            return int(min(cap, team.balance)), False

    return Rival


STRONG, WEAKER = _rival(Climber), _rival(QueueJumperT500)


def game(job):
    """One game; bot=None: only rivals (to compare their prices with the real ones)."""
    bot, seed = job
    rng = random.Random(seed)
    me = rng.randrange(20) if bot else None
    engine = Engine(load_runtime_map(MAPS[seed % len(MAPS)]), list(range(20)), starting_balance=100_000,
                    playing_ticks=500 if bot else 2, rng=random.Random(rng.getrandbits(32)),
                    rules=GameRules(auction_round_duration_ms=10_000))
    market, rivals = Market(seed), [i for i in range(20) if i != me]
    bots = [STYLES[bot](i) if i == me else (STRONG if i % 2 else WEAKER)(i, market, rivals) for i in range(20)]
    if bot:
        bots[me].cfg.update(timing="open", jump_when_securing=False)  # as play_live --no-snipe
    play(engine, bots)
    values = sorted((Winner._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
    rank = lambda sid: values.index(Winner._worth(engine, sid)) / (len(values) - 1)
    sold = [(rank(r.store_id), r.high_bid.amount, r.high_bid.team_id)
            for r in engine.auction_rounds.values() if r.high_bid]
    if not bot:
        return sold
    worth = [engine.net_worth(i) for i in range(20)]
    mine = [(price, position) for position, price, team in sold if team == me]
    return {"net": worth[me], "rank": 1 + sum(w > worth[me] for w in worth),
            # the failure of 2026-12-06: both slots filled with weak stores while cash was left
            "weak_only": bool(mine) and all(position >= 0.6 for _, position in mine) and len(mine) == 2,
            "weak_first": bool(mine) and mine[0][1] >= 0.6 and mine[0][0] < 5_000}


def table(title: str, sold) -> None:
    print(title)
    for low, high in ((0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 1.01)):
        prices = [p for r, p in sold if low <= r < high]
        print(f"  store rank {low:.1f}-{min(high, 1):.1f}: median {st.median(prices):7,.0f}   under 5,000: "
              f"{sum(p < 5000 for p in prices) / len(prices):4.0%}   n {len(prices)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--bots", default="winner,climber")
    args = parser.parse_args()
    with Pool(args.workers) as pool:
        table("real games", [(r, p) for r, p, _ in SALES])
        fields = pool.map(game, [(None, s) for s in range(args.games)])
        table("calibrated field", [(r, p) for sold in fields for r, p, _ in sold])
        for bot in args.bots.split(","):
            rows = pool.map(game, [(bot, 700_000 + i) for i in range(args.games)])
            print(f"{bot:10} net mean {st.mean(r['net'] for r in rows):11,.0f} median "
                  f"{st.median(r['net'] for r in rows):11,.0f} rank {st.mean(r['rank'] for r in rows):4.1f}  "
                  f"cheap weak first store {sum(r['weak_first'] for r in rows) / len(rows):4.0%}  "
                  f"two weak stores {sum(r['weak_only'] for r in rows) / len(rows):4.0%}")


if __name__ == "__main__":
    main()
