"""Which catalog strategies are really different? (openspec/changes/catalog-strategies, task 3)

    python -m bot.training.strategy_independence --seeds 0:20 --workers 8 \
        --out openspec/changes/catalog-strategies/results/independence

Two measurements:
- games: each candidate plays the same seeds and the same focus seat in two fields
  (older rule styles, and the other catalog bots);
- actions: every candidate is asked to act on the same recorded states, and its
  answer is converted to the shared v6 interface before comparing.

A candidate is kept if it differs in at least 30% of states from every candidate
kept before it, taken in order of mean net worth. Held-out styles never appear,
and the seeds must stay below the evaluator's selection and final ranges.
"""
from __future__ import annotations

import argparse
import copy
import csv
import statistics
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path

from .interface import BID_PASS, CONTRACT_SIGN, auction_action_from_bid, capture_playing
from .simulator.engine import AUCTION
from .simulator.rival_styles import CATALOG, STYLES
from .tournament.common import BACKGROUND_STYLES, TEAMS, Game

HELD_OUT = {"style_switcher", "zone_portfolio", "fast_adaptive"}  # evaluate-candidates/notes/jerry.md
THRESHOLD = 0.30
FIELDS = ("rules", "catalog")


def field_specs(candidate: str, field: str, seed: int) -> tuple[list[str], int]:
    """20 specs with the candidate in seat seed % 20; the same rivals for every candidate."""
    if field == "rules":
        pool = [s for s in BACKGROUND_STYLES if s not in HELD_OUT]
    else:
        pool = list(CATALOG)
    seat = seed % TEAMS
    specs = [f"rule:{pool[(i + seed) % len(pool)]}" for i in range(TEAMS)]
    specs[seat] = f"rule:{candidate}"
    return specs, seat


def play_one(job: tuple[str, str, int]) -> dict:
    candidate, field, seed = job
    specs, seat = field_specs(candidate, field, seed)
    engine = Game(seed, specs).run()
    team = engine.teams[seat]
    return {"candidate": candidate, "field": field, "seed": seed, "net_worth": engine.net_worth(seat),
            "stores": len(team.owned_stores), "qualified": int(bool(team.owned_stores))}


def auction_key(engine, seat: int, name: str):
    store, amount = STYLES[name](seat).decide_auction(engine)
    action, _ = auction_action_from_bid(engine, seat, store if amount is not None else None, amount)
    return None if action["bid"] == BID_PASS else (action["store"], action["bid"])


def playing_key(engine, seat: int, name: str):
    actions, _ = capture_playing(engine, seat, STYLES[name](seat))
    key = []
    for store, a in sorted(actions.items()):
        detail = (a["supplier"], a["markup"], a["quantity"], a["duration"]) if a["contract"] == CONTRACT_SIGN else ()
        key.append((store, a["price"], a["contract"]) + detail)
    return tuple(key)


def record_states(job: tuple[int, int, int]) -> list[tuple[str, dict]]:
    """Plays one catalog-only game and returns (phase, {candidate: action}) at sampled states."""
    seed, auction_stride, tick_stride = job
    specs = [f"rule:{CATALOG[(i + seed) % len(CATALOG)]}" for i in range(TEAMS)]
    game, rows, step = Game(seed, specs), [], 0
    while not game.done:
        engine = game.engine
        auction = engine.phase == AUCTION
        if step % (auction_stride if auction else tick_stride) == 0:
            seats = [t for t, team in engine.teams.items()
                     if (len(team.owned_stores) < engine.max_stores_per_team if auction else team.owned_stores)]
            if seats:
                seat = seats[(seed + step) % len(seats)]
                answers = {}
                for name in CATALOG:
                    probe = copy.deepcopy(engine, {id(engine.map): engine.map})
                    answers[name] = (auction_key if auction else playing_key)(probe, seat, name)
                rows.append(("auction" if auction else "playing", answers))
        game.step()
        step += 1
    return rows


def difference(states, a: str, b: str) -> float:
    """Mean of the auction and playing disagreement rates.

    Auction states where both pass carry no information, so they are left out.
    """
    rates = []
    for phase in ("auction", "playing"):
        pairs = [(r[a], r[b]) for p, r in states if p == phase]
        if phase == "auction":
            pairs = [(x, y) for x, y in pairs if x is not None or y is not None]
        if pairs:
            rates.append(sum(x != y for x, y in pairs) / len(pairs))
    return statistics.mean(rates) if rates else 0.0


def build_report(rows: list[dict], states) -> tuple[str, list[dict], list[dict]]:
    by = {(r["candidate"], r["field"], r["seed"]): r for r in rows}
    seeds = sorted({r["seed"] for r in rows})
    summary = []
    for name in CATALOG:
        item = {"candidate": name}
        for field in FIELDS:
            games = [by[name, field, s] for s in seeds]
            values = [g["net_worth"] for g in games]
            item[f"mean_{field}"] = round(statistics.mean(values))
            item[f"sd_{field}"] = round(statistics.stdev(values)) if len(values) > 1 else 0
            item[f"qualified_{field}"] = sum(g["qualified"] for g in games) / len(games)
            item[f"stores_{field}"] = statistics.mean(g["stores"] for g in games)
        item["mean"] = round(statistics.mean(item[f"mean_{f}"] for f in FIELDS))
        summary.append(item)
    summary.sort(key=lambda x: -x["mean"])

    diffs = {frozenset(p): difference(states, *p) for p in combinations(CATALOG, 2)}
    kept, merged = [], []
    for item in summary:
        name = item["candidate"]
        close = [k for k in kept if diffs[frozenset((name, k))] < THRESHOLD]
        if close:
            merged.append((name, min(close, key=lambda k: diffs[frozenset((name, k))])))
        else:
            kept.append(name)

    pairs = []
    keys = [(s, f) for s in seeds for f in FIELDS]
    for a, b in combinations(CATALOG, 2):
        wins = sum(by[a, f, s]["net_worth"] > by[b, f, s]["net_worth"] for s, f in keys)
        pairs.append({"a": a, "b": b, "action_difference": round(diffs[frozenset((a, b))], 3),
                      "a_win_rate": wins / len(keys)})

    lines = ["# Strategy independence", "", f"**Kept strategies (expert count): {len(kept)}**", "",
             ", ".join(f"`{k}`" for k in kept), "", "## Merged", ""]
    lines += [f"- `{name}` into `{into}` (differs in {diffs[frozenset((name, into))]:.0%})"
              for name, into in merged] or ["- none"]
    lines += ["", f"## Results ({len(seeds)} seeds per field, {len(states)} compared states)", "",
              "| bot | mean | rules field | sd | qualified | stores | catalog field | sd | qualified | stores |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for x in summary:
        cells = [x["candidate"], x["mean"]]
        for f in FIELDS:
            cells += [x[f"mean_{f}"], x[f"sd_{f}"], f"{x[f'qualified_{f}']:.0%}", f"{x[f'stores_{f}']:.2f}"]
        lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    lines += ["", "Action difference and paired win rate for every pair are in `pairs.csv`.", ""]
    return "\n".join(lines), summary, pairs


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", default="0:20", help="start:stop, stop excluded")
    parser.add_argument("--state-games", type=int, default=8)
    parser.add_argument("--auction-stride", type=int, default=7)
    parser.add_argument("--tick-stride", type=int, default=5)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", default="openspec/changes/catalog-strategies/results/independence")
    args = parser.parse_args()
    start, stop = (int(x) for x in args.seeds.split(":"))
    if stop > 5000:
        parser.error("seeds from 5000 up are reserved by evaluate-candidates")

    jobs = [(name, field, seed) for name in CATALOG for field in FIELDS for seed in range(start, stop)]
    state_jobs = [(seed, args.auction_stride, args.tick_stride) for seed in range(start, start + args.state_games)]
    with Pool(args.workers) as pool:
        rows = pool.map(play_one, jobs)
        states = [s for game in pool.map(record_states, state_jobs) for s in game]

    report, summary, pairs = build_report(rows, states)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(report)
    write_csv(out / "games.csv", rows)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "pairs.csv", pairs)
    print(report)


if __name__ == "__main__":
    main()
