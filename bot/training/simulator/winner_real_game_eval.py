"""Paired Winner ablation on simulator fields built from real games 12, 13, 17, and 20.

Run through the Colab GPU runner (the simulation itself is CPU-bound):

    python -m bot.training.simulator.winner_real_game_eval --games 20 --workers 2

The field definitions, clone profiles, and replay engine come from
``real-field/clones/learn.py``. This is a counterfactual simulation against
real-game-derived profiles, not an exact replay of the server's original bids.
Game 20's profiles are extracted from its committed raw archive when selected.
The field runner invokes Winner's 700ms snipe in 250ms virtual steps; it cannot
validate real network latency or guarantee the server receives the bid in time.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import statistics
import sys
import tarfile
import tempfile
from multiprocessing import Pool
from pathlib import Path
from typing import Any


VARIANTS: dict[str, dict[str, float]] = {
    "current": {},
    "second_075": {"second_open": 0.75},
    "second_full": {"second_open": 1.0},
    "elite_089": {"elite_frac": 0.89},
}
REAL_FIELD = (Path(__file__).resolve().parents[3] / "openspec" / "changes" /
              "catalog-strategies" / "real-field")
CLONE_DIR = REAL_FIELD / "clones"
_LEARN = None
_GAME20 = None
_GAME20_TEMP = None


def _load_learn():
    global _LEARN
    if _LEARN is not None:
        return _LEARN
    sys.path[:0] = [str(CLONE_DIR), str(REAL_FIELD), str(REAL_FIELD.parents[3])]
    spec = importlib.util.spec_from_file_location("spicerush_real_game_learn", CLONE_DIR / "learn.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load real-game field definitions from {CLONE_DIR}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _LEARN = module
    return module


def _load_game20() -> dict[str, Any]:
    """Extract game 20's committed raw recording and build its opponent profiles."""
    global _GAME20, _GAME20_TEMP
    if _GAME20 is not None:
        return _GAME20
    archive_path = REAL_FIELD / "logs" / "20261206-030035-game20-practice-base.tar.gz"
    _GAME20_TEMP = tempfile.TemporaryDirectory(prefix="spicerush-game20-")
    root = Path(_GAME20_TEMP.name).resolve()
    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive.getmembers():
            target = (root / member.name).resolve()
            if target != root and root not in target.parents:
                raise ValueError(f"unsafe path in game 20 archive: {member.name}")
        archive.extractall(root)
    game_json = next(root.rglob("game.json"), None)
    if game_json is None:
        raise FileNotFoundError("game.json is missing from the game 20 archive")
    spec = importlib.util.spec_from_file_location("spicerush_game20_profiles", CLONE_DIR / "profiles.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load profile extractor from {CLONE_DIR}")
    profiles_module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = profiles_module
    spec.loader.exec_module(profiles_module)
    dump, teams, reservation = profiles_module.extract(game_json.parent)
    _GAME20 = {"R": reservation, "map": dump.snapshot, "ticks": dump.ticks, "teams": teams}
    return _GAME20


def _game(job: tuple[str, str, int]) -> dict[str, Any]:
    field, variant, seed = job
    learn = _load_learn()
    settings = VARIANTS[variant]
    source_field = "game17" if field == "game20" else field
    rng = random.Random(f"{source_field}-{seed}")
    candidate_team = rng.randrange(20)
    holder: dict[str, Any] = {}
    original_contender = learn.contender
    original_play = learn.C.play

    def candidate_with_settings(name, seat, genes):
        bot = original_contender(name, seat, genes)
        if name == "winner" and seat == candidate_team and settings:
            bot.cfg.update(settings)
        return bot

    def capture_play(engine, bots):
        holder["engine"] = engine
        empty_ticks, store_ticks = 0, 0
        original_step = engine.step_tick

        def tracked_step():
            nonlocal empty_ticks, store_ticks
            if engine.phase == "PLAYING":
                result = original_step()
                # Count the actual post-delivery, post-sale end-of-tick shelf state.
                owned = engine.teams[candidate_team].owned_stores
                store_ticks += len(owned)
                empty_ticks += sum(engine.store_stock[sid] == 0 for sid in owned)
                return result
            return original_step()

        engine.step_tick = tracked_step
        try:
            result = original_play(engine, bots)
            holder["empty_ticks"] = empty_ticks
            holder["store_ticks"] = store_ticks
            return result
        finally:
            engine.step_tick = original_step

    old_g17, old_t17 = learn.G17, learn.T17
    if field == "game20":
        learn.G17 = _load_game20()
        learn.T17 = {name: profile for name, profile in learn.G17["teams"].items() if profile["stores"]}
    learn.contender = candidate_with_settings
    learn.C.play = capture_play
    try:
        score, net_worth, rank = learn.game((source_field, "winner", seed, None))
    finally:
        learn.contender = original_contender
        learn.C.play = original_play
        learn.G17, learn.T17 = old_g17, old_t17

    engine = holder["engine"]
    owned = sorted(engine.teams[candidate_team].owned_stores)
    bot = learn.STYLES["winner"](candidate_team)
    store_values = sorted((bot._worth(engine, sid) for sid in range(len(engine.map.stores))
                           if engine.map.stores[sid].zone_ids), reverse=True)
    purchases, spent = [], 0
    for sid in owned:
        winner = next((auction.winner for auction in engine.auction_rounds.values()
                       if auction.store_id == sid and auction.winner and auction.winner[0] == candidate_team), None)
        paid = int(winner[1]) if winner else 0
        spent += paid
        value = bot._worth(engine, sid)
        round_ = next((auction for auction in engine.auction_rounds.values()
                       if auction.store_id == sid and auction.winner and auction.winner[0] == candidate_team), None)
        winning_bid = next((bid for bid in reversed(round_.bids)
                            if bid.team_id == candidate_team and bid.amount == paid), None) if round_ else None
        bid_left_ms = round_.ends_at_ms - winning_bid.timestamp_ms if winning_bid else None
        purchases.append({"store_id": sid, "value": value,
                          "value_rank": 1 + sum(other > value for other in store_values), "paid": paid,
                          "winning_bid_ms_before_end": bid_left_ms})
    mean_field_worth = statistics.mean(engine.net_worth(tid) for tid in engine.teams)
    store_ticks = holder.get("store_ticks", 0)
    return {
        "field": field,
        "variant": variant,
        "seed": seed,
        "team_id": candidate_team,
        "score_over_field_mean": score,
        "net_worth": net_worth,
        "mean_field_net_worth": mean_field_worth,
        "rank": rank,
        "top3": rank <= 3,
        "qualified": bool(owned),
        "store_count": len(owned),
        "stores": purchases,
        "store_value_rank_mean": statistics.mean(p["value_rank"] for p in purchases) if purchases else None,
        "auction_spend": spent,
        "revenue": engine.teams[candidate_team].total_revenue,
        "empty_end_tick_stock_share": holder.get("empty_ticks", 0) / store_ticks if store_ticks else None,
    }


def _mean(values: list[float]) -> float | None:
    return statistics.mean(values) if values else None


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    store_ranks = [r["store_value_rank_mean"] for r in rows if r["store_value_rank_mean"] is not None]
    empty_shares = [r["empty_end_tick_stock_share"] for r in rows
                    if r["empty_end_tick_stock_share"] is not None]
    worth = [r["net_worth"] for r in rows]
    return {
        "games": len(rows),
        "mean_net_worth": _mean(worth),
        "median_net_worth": statistics.median(worth) if worth else None,
        "mean_score_over_field_mean": _mean([r["score_over_field_mean"] for r in rows]),
        "mean_rank": _mean([r["rank"] for r in rows]),
        "top3_rate": _mean([float(r["top3"]) for r in rows]),
        "qualification_rate": _mean([float(r["qualified"]) for r in rows]),
        "mean_store_count": _mean([r["store_count"] for r in rows]),
        "mean_store_value_rank": _mean(store_ranks),
        "mean_auction_spend": _mean([r["auction_spend"] for r in rows]),
        "mean_revenue": _mean([r["revenue"] for r in rows]),
        "empty_end_tick_stock_share": _mean(empty_shares),
        "median_winning_bid_ms_before_end": statistics.median(
            [store["winning_bid_ms_before_end"] for row in rows for store in row["stores"]
             if store["winning_bid_ms_before_end"] is not None]
        ) if any(store["winning_bid_ms_before_end"] is not None
                 for row in rows for store in row["stores"]) else None,
    }


def _paired_diff(base: list[dict[str, Any]], other: list[dict[str, Any]], key: str) -> dict[str, float | int]:
    left = {r["seed"]: r[key] for r in base if r[key] is not None}
    right = {r["seed"]: r[key] for r in other if r[key] is not None}
    diffs = [right[s] - left[s] for s in left.keys() & right.keys()]
    if not diffs:
        return {"mean": 0.0, "ci95_low": 0.0, "ci95_high": 0.0, "n": 0}
    mean = statistics.mean(diffs)
    half = 1.96 * statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
    return {"mean": mean, "ci95_low": mean - half, "ci95_high": mean + half, "n": len(diffs)}


def run(games: int = 20, workers: int = 2, first_seed: int = 980_000,
        variants: tuple[str, ...] = tuple(VARIANTS), fields: tuple[str, ...] | None = None) -> dict[str, Any]:
    if type(games) is not int or games < 1:
        raise ValueError("games must be a positive integer")
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    learn = _load_learn()
    if any(v not in VARIANTS for v in variants) or "current" not in variants:
        raise ValueError("variants must be known and include current")
    available_fields = learn.TRAIN + learn.UNSEEN + ("game20",)
    selected_fields = fields or tuple(available_fields)
    if not selected_fields or any(field not in available_fields for field in selected_fields):
        raise ValueError("fields must be a nonempty subset of the recorded-game fields")
    jobs = [(field, variant, seed)
            for field in selected_fields
            for variant in variants
            for seed in range(first_seed, first_seed + games)]
    with Pool(workers) as pool:
        rows = pool.map(_game, jobs, chunksize=2)
    grouped = {(field, variant): [r for r in rows if r["field"] == field and r["variant"] == variant]
               for field in selected_fields for variant in variants}
    report: dict[str, Any] = {
        "scope": "paired Winner policy ablation on real-game-derived fields",
        "source_fields": list(selected_fields),
        "seed_start": first_seed,
        "seed_end": first_seed + games - 1,
        "variants": VARIANTS,
        "fields": {},
        "limits": [
            "game 12/13/17/20 profiles are real-game-derived opponent policies; they do not replay exact original actions",
            "simulator fields are for paired policy comparisons and did not predict an unseen game reliably",
            "the 700ms snipe is approximated on a 250ms virtual clock; real network arrival timing remains unverified",
            "empty end-of-tick stock is reported, not a reconstruction of every shelf's within-tick stockout time",
        ],
        "rows": rows,
    }
    for field in selected_fields:
        baseline = grouped[(field, "current")]
        report["fields"][field] = {}
        for variant in variants:
            sample = grouped[(field, variant)]
            summary = _aggregate(sample)
            if variant != "current":
                summary["paired_delta_vs_current"] = {
                    key: _paired_diff(baseline, sample, key)
                    for key in ("score_over_field_mean", "net_worth", "rank", "store_count")
                }
            report["fields"][field][variant] = summary
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=20, help="per variant and real-game-derived field")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--first-seed", type=int, default=980_000)
    parser.add_argument("--variants", default=",".join(VARIANTS))
    parser.add_argument("--fields", help="comma-separated subset; default includes six train, three held-out and game20 fields")
    parser.add_argument("--json", type=Path, default=Path("runs/results/winner-real-fields/report.json"))
    args = parser.parse_args()
    selected_fields = tuple(args.fields.split(",")) if args.fields else None
    report = run(args.games, args.workers, args.first_seed,
                 tuple(args.variants.split(",")), selected_fields)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(args.json), "fields": report["fields"], "limits": report["limits"]}, indent=2))


if __name__ == "__main__":
    main()
