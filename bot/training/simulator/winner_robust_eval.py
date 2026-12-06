"""Paired ablation of KaiLess's current Winner auction caps across the four clone fields.

Run only on the Colab GPU runner (CPU workers are used inside the GPU runtime):

    python -m bot.training.simulator.winner_robust_eval --games 40 --workers 2

Fields and opponent profiles come from real-field/clones/fields.py. The field
runner intentionally uses open bidding, so this measures cap and late-round
store-choice behavior, not live snipe timing or unseen real-team behavior.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import statistics
import sys
from multiprocessing import Pool
from pathlib import Path
from typing import Any


VARIANTS: dict[str, dict[str, float]] = {
    "current": {},
    "second_075": {"second_open": 0.75},
    "second_full": {"second_open": 1.0},
    "elite_089": {"elite_frac": 0.89},
}
FIELDS_DIR = (Path(__file__).resolve().parents[3] / "openspec" / "changes" /
              "catalog-strategies" / "real-field")
_FIELDS = None


def _load_fields():
    global _FIELDS
    if _FIELDS is not None:
        return _FIELDS
    clone_dir = FIELDS_DIR / "clones"
    sys.path[:0] = [str(clone_dir), str(FIELDS_DIR), str(FIELDS_DIR.parents[3])]
    spec = importlib.util.spec_from_file_location("spicerush_clone_fields", clone_dir / "fields.py")
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load clone fields from {clone_dir}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _FIELDS = module
    return module


def _game(job: tuple[str, str, int]) -> dict[str, Any]:
    field_name, variant_name, seed = job
    fields = _load_fields()
    settings = VARIANTS[variant_name]
    holder: dict[str, Any] = {}
    original_play = fields.play

    def capture_play(engine, bots):
        holder["engine"] = engine
        rng = random.Random(f"{field_name}-{seed}")
        team_id = rng.randrange(20)
        empty, observations = 0, 0
        original_step = engine.step_tick

        def tracked_step():
            nonlocal empty, observations
            if engine.phase == "PLAYING":
                owned = engine.teams[team_id].owned_stores
                observations += len(owned)
                empty += sum(engine.store_stock[sid] == 0 for sid in owned)
            return original_step()

        engine.step_tick = tracked_step
        try:
            result = original_play(engine, bots)
            holder["empty_shelf_ticks"] = empty
            holder["owned_store_tick_observations"] = observations
            return result
        finally:
            engine.step_tick = original_step
    fields.play = capture_play
    try:
        net, rank, stores = fields.game((field_name, "winner", seed, settings))
    finally:
        fields.play = original_play
    engine = holder["engine"]
    rng = random.Random(f"{field_name}-{seed}")
    team_id = rng.randrange(20)
    owned = sorted(engine.teams[team_id].owned_stores)
    style = fields.STYLES["winner"](team_id)
    values = sorted((style._worth(engine, sid) for sid in range(len(engine.map.stores))
                     if engine.map.stores[sid].zone_ids), reverse=True)
    purchases = []
    spent = 0
    for sid in owned:
        result = next((auction.winner for auction in engine.auction_rounds.values()
                       if auction.store_id == sid and auction.winner and auction.winner[0] == team_id), None)
        paid = int(result[1]) if result else 0
        spent += paid
        value = style._worth(engine, sid)
        purchases.append({
            "store_id": sid,
            "value": value,
            "value_rank": 1 + values.index(value),
            "paid": paid,
        })
    mean_field_worth = statistics.mean(engine.net_worth(tid) for tid in engine.teams)
    empty_observations = holder.get("owned_store_tick_observations", 0)
    empty_share = (holder.get("empty_shelf_ticks", 0) / empty_observations
                   if empty_observations else None)
    return {
        "field": field_name,
        "variant": variant_name,
        "seed": seed,
        "team_id": team_id,
        "net_worth": net,
        "relative_worth": net / max(1.0, mean_field_worth) if stores else -1.0,
        "rank": rank,
        "top3": rank <= 3,
        "qualified": bool(stores),
        "store_count": stores,
        "stores": purchases,
        "store_value_rank_mean": statistics.mean(p["value_rank"] for p in purchases) if purchases else None,
        "auction_spend": spent,
        "empty_shelf_tick_share": empty_share,
    }


def _mean(values: list[float]) -> float | None:
    return statistics.mean(values) if values else None


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ranks = [r["rank"] for r in rows]
    worth = [r["net_worth"] for r in rows]
    store_ranks = [r["store_value_rank_mean"] for r in rows if r["store_value_rank_mean"] is not None]
    empty = [r["empty_shelf_tick_share"] for r in rows if r["empty_shelf_tick_share"] is not None]
    return {
        "games": len(rows),
        "mean_net_worth": _mean(worth),
        "median_net_worth": statistics.median(worth) if worth else None,
        "mean_relative_worth": _mean([r["relative_worth"] for r in rows]),
        "mean_rank": _mean(ranks),
        "top3_rate": _mean([float(r["top3"]) for r in rows]),
        "qualification_rate": _mean([float(r["qualified"]) for r in rows]),
        "mean_store_count": _mean([r["store_count"] for r in rows]),
        "mean_store_value_rank": _mean(store_ranks),
        "mean_auction_spend": _mean([r["auction_spend"] for r in rows]),
        "empty_shelf_tick_share": _mean(empty),
    }


def _paired_diff(base: list[dict[str, Any]], other: list[dict[str, Any]], key: str) -> dict[str, float]:
    left = {r["seed"]: r[key] for r in base if r[key] is not None}
    right = {r["seed"]: r[key] for r in other if r[key] is not None}
    diffs = [right[s] - left[s] for s in left.keys() & right.keys()]
    if not diffs:
        return {"mean": 0.0, "ci95_low": 0.0, "ci95_high": 0.0, "n": 0}
    mean = statistics.mean(diffs)
    half = 1.96 * statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
    return {"mean": mean, "ci95_low": mean - half, "ci95_high": mean + half, "n": len(diffs)}


def run(games: int = 40, workers: int = 2, first_seed: int = 980_000,
        variants: tuple[str, ...] = tuple(VARIANTS)) -> dict[str, Any]:
    if type(games) is not int or games < 1:
        raise ValueError("games must be a positive integer")
    if type(workers) is not int or workers < 1:
        raise ValueError("workers must be a positive integer")
    if any(v not in VARIANTS for v in variants) or "current" not in variants:
        raise ValueError("variants must be known and include current")
    seeds = range(first_seed, first_seed + games)
    jobs = [(field, variant, seed) for field in _load_fields().FIELDS
            for variant in variants for seed in seeds]
    with Pool(workers) as pool:
        rows = pool.map(_game, jobs, chunksize=2)
    grouped = {(field, variant): [r for r in rows if r["field"] == field and r["variant"] == variant]
               for field in _load_fields().FIELDS for variant in variants}
    report: dict[str, Any] = {
        "scope": "paired auction-cap ablation; clone fields; simulated open bidding",
        "seed_start": first_seed,
        "seed_end": first_seed + games - 1,
        "variants": VARIANTS,
        "fields": {},
        "limits": [
            "the clone fields do not predict unseen real games reliably",
            "open bidding is used; live 700ms snipe timing is not tested",
            "empty-shelf share is measured from the exact game loop, not inferred",
        ],
        "rows": rows,
    }
    for field in _load_fields().FIELDS:
        base = grouped[(field, "current")]
        report["fields"][field] = {}
        for variant in variants:
            sample = grouped[(field, variant)]
            report["fields"][field][variant] = _aggregate(sample)
            if variant != "current":
                report["fields"][field][variant]["paired_delta_vs_current"] = {
                    key: _paired_diff(base, sample, key)
                    for key in ("net_worth", "rank", "relative_worth", "store_count")
                }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=40, help="per variant and field")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--first-seed", type=int, default=980_000)
    parser.add_argument("--variants", default=",".join(VARIANTS))
    parser.add_argument("--json", type=Path, default=Path("runs/results/winner-ablation/report.json"))
    args = parser.parse_args()
    report = run(args.games, args.workers, args.first_seed, tuple(args.variants.split(",")))
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(args.json), "fields": report["fields"], "limits": report["limits"]}, indent=2))


if __name__ == "__main__":
    main()
