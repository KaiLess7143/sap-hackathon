"""R4: does `rule:champion` on main play as well as the research champion?

    python openspec/changes/catalog-strategies/champion_check.py --jobs $(nproc)

Both run in the research harness (research/strategy/scripts), on main's engine,
in the published setting: 20 teams, 50 ticks, 200 games per field, seeds from 1,
the same background and the same seat for every probe.

Probes:
- research: champ.py as published;
- port: the `champion` bot in rival_styles.py (snipes with 1100 ms left);
- port_snipe450: the port with the research's 450 ms, to separate timing from the rest.

The port reads the engine directly, so unlike champ.py it sees auction state
without network latency. Its bids still arrive after the harness latency.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
os.environ["SIM_REF"] = str(ROOT)  # the harness imports bot.training.simulator from here
sys.path[:0] = [str(ROOT), str(ROOT / "research" / "strategy" / "scripts")]

from champion.champ import ChampGame, make  # noqa: E402
from tournament.harness import Strategy, default_map  # noqa: E402
from tournament.run_tournament import MIXES, expand  # noqa: E402

from bot.training.simulator.rival_styles import Champion as PortedChampion  # noqa: E402

PUBLISHED = {"naive_heavy": 287_380, "mixed": 182_407}  # 06-champion-ablation.md, 20 teams
PROBES = ("research", "port", "port_snipe450")
SETTINGS = {"port": {}, "port_snipe450": {"snipe_ms": 450}}
TEAMS, TICKS = 20, 50


class Ported(Strategy):
    """Drives the ported bot through the harness hooks."""

    fast = True  # like the research champion, it acts first after each tick

    def __init__(self, **settings):
        self.settings = settings
        self.bot = None
        self.sent = -10**9

    def setup(self, ctx):
        self.bot = PortedChampion(ctx.team_id, **self.settings)

    def auction_step(self, ctx, snap):
        engine = ctx._g.engine  # the port is written against the engine, as on main
        if engine.now_ms - self.sent <= engine.rules.auction_bid_cooldown_ms:
            return None  # a bid of ours may still be in flight
        store, amount = self.bot.decide_auction(engine)
        auction = engine.round_for_store(store)
        if auction is None or amount is None:
            return None
        self.sent = engine.now_ms
        return auction.id, amount

    def on_playing_start(self, ctx):
        self.bot.act_playing(ctx._g.engine)

    def on_tick(self, ctx):
        if ctx.tick > 0:  # tick 0 is handled by on_playing_start
            self.bot.act_playing(ctx._g.engine)


def play(job):
    field, probe, seed = job
    labels = expand(MIXES[field], TEAMS - 1) + ["__PROBE__"]
    random.Random(seed).shuffle(labels)
    seat = labels.index("__PROBE__")
    strategies = []
    for label in labels:
        if label != "__PROBE__":
            strategies.append((label, make(label)))
        elif probe == "research":
            strategies.append((probe, make("champ")))
        else:
            strategies.append((probe, Ported(**SETTINGS[probe])))
    result = ChampGame(default_map(), strategies, seed=seed, playing_ticks=TICKS).play()[seat]
    return {"field": field, "probe": probe, "seed": seed, "net_worth": result.net_worth, "rank": result.rank,
            "dnq": result.classification == "DNQ", "stores": len(result.stores), "paid": result.paid}


def half_width(values):
    return 1.96 * statistics.stdev(values) / math.sqrt(len(values)) if len(values) > 1 else 0.0


def report(rows, games):
    lines = ["# R4: ported champion against the research champion", "",
             f"{TEAMS} teams, {TICKS} ticks, {games} games per field, seeds 1-{games}, engine on main.", ""]
    for field, published in PUBLISHED.items():
        cell = {p: {r["seed"]: r for r in rows if r["field"] == field and r["probe"] == p} for p in PROBES}
        lines += [f"## {field} (published: {published:,})", "",
                  "| probe | mean net worth ± 95% | vs research, paired ± 95% | rank | DNQ | stores | paid |",
                  "|---|---|---|---|---|---|---|"]
        for probe in PROBES:
            got = list(cell[probe].values())
            worth = [r["net_worth"] for r in got]
            diff = [r["net_worth"] - cell["research"][r["seed"]]["net_worth"] for r in got]
            lines.append(
                f"| {probe} | {statistics.mean(worth):,.0f} ± {half_width(worth):,.0f} "
                f"| {statistics.mean(diff):+,.0f} ± {half_width(diff):,.0f} "
                f"| {statistics.mean(r['rank'] for r in got):.2f} | {sum(r['dnq'] for r in got) / len(got):.0%} "
                f"| {statistics.mean(r['stores'] for r in got):.2f} "
                f"| {statistics.mean(r['paid'] for r in got):,.0f} |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--jobs", type=int, default=os.cpu_count())
    parser.add_argument("--out", default=str(Path(__file__).parent / "results" / "champion-check"))
    args = parser.parse_args()
    jobs = [(field, probe, seed) for field in PUBLISHED for probe in PROBES for seed in range(1, args.games + 1)]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        rows = list(pool.map(play, jobs, chunksize=4))
    text = report(rows, args.games)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
