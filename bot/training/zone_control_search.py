"""Paired 500-tick search for Jerry's overlap and zone-control strategies.

Run only through the Colab request runner, as required by openspec/RUNS.md:
    python -m bot.training.zone_control_search --workers 8 --screen-games 100 \
        --search-games 50 --validation-games 400 --output openspec/changes/catalog-strategies/real-field/rivals/networth_search.json
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics as st
import time
from multiprocessing import Pool
from pathlib import Path

from bot.training.simulator import jerry_zone_variants  # registers isolated candidates
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tune_es import _play

HERE = Path(__file__).resolve().parents[2] / "openspec/changes/catalog-strategies/real-field"
BOT_NAMES = ["winner", "zone_share", "population_control", "overlap_compound", "three_store_control"]
RIVALS = [
    "winner", "climber", "climber", "rival_reader_live", "queue_jumper_live", "bargain_hunter_live",
    "queue_jumper_t500", "bargain_hunter_t500", "adaptive_snipe_t500", "sniper_t500", "two_store",
    "monopoly_hunter", "bigzone_fighter", "champion", "secure_first", "value", "strong",
    "zone_portfolio", "fast_adaptive",
]
SEARCH = {
    "zone_share": [
        {"anchor_frac": 0.45, "shade": 0.62, "secure_frac": 0.55, "patience": 0.45, "late_rounds": 16},
        {"anchor_frac": 0.55, "shade": 0.72, "secure_frac": 0.65, "patience": 0.25, "late_rounds": 24},
        {"anchor_frac": 0.65, "shade": 0.82, "secure_frac": 0.78, "patience": 0.0, "late_rounds": 32},
    ],
    "population_control": [
        {"control_bonus": b, "anchor_frac": a, "secure_frac": s, "late_rounds": late}
        for b, a, s, late in ((0.0, 0.45, 0.55, 16), (0.75, 0.55, 0.65, 24), (1.5, 0.65, 0.78, 32))
    ],
    "overlap_compound": [
        {"overlap_bonus": b, "anchor_frac": a, "secure_frac": s, "late_rounds": late}
        for b, a, s, late in ((0.0, 0.45, 0.55, 16), (0.9, 0.55, 0.65, 24), (1.8, 0.65, 0.78, 32))
    ],
    "three_store_control": [
        {"majority_bonus": b, "anchor_frac": a, "secure_frac": s, "late_rounds": late}
        for b, a, s, late in ((0.0, 0.45, 0.55, 16), (0.8, 0.55, 0.65, 24), (1.6, 0.65, 0.78, 32))
    ],
}


def play(job: tuple) -> tuple:
    bot_name, settings, seed, ticks = job
    rng = random.Random(seed)
    participants = [(bot_name, True), *((rival, False) for rival in RIVALS)]
    seats = list(range(20))
    rng.shuffle(seats)
    order = [None] * 20
    for participant, seat in zip(participants, seats):
        order[seat] = participant
    game_map = load_runtime_map(json.loads((HERE / "map.json").read_text()))
    engine = Engine(game_map, list(range(20)), starting_balance=100_000, playing_ticks=ticks,
                    rng=random.Random(rng.getrandbits(32)),
                    rules=GameRules(auction_round_duration_ms=10_000))
    bots = [STYLES[name](i) for i, (name, _) in enumerate(order)]
    candidate_seat = next(i for i, (_, is_candidate) in enumerate(order) if is_candidate)
    bots[candidate_seat].cfg.update(settings)
    _play(engine, bots)
    worth = engine.net_worth(candidate_seat)
    stores = sorted(engine.teams[candidate_seat].owned_stores)
    rank = 1 + sum(engine.net_worth(i) > worth for i in range(20))
    auction_spent = sum(r.winner[1] for r in engine.auction_rounds.values()
                        if r.winner is not None and r.winner[0] == candidate_seat)
    store_value = sum(sum(game_map.zones[z].population / len(game_map.zones[z].store_ids)
                          for z in game_map.stores[sid].zone_ids) for sid in stores)
    owned_zones = [{z for z in game_map.stores[sid].zone_ids} for sid in stores]
    overlaps = any(owned_zones[i] & owned_zones[j]
                   for i in range(len(owned_zones)) for j in range(i + 1, len(owned_zones)))
    zone_shares = []
    for zone in game_map.zones:
        eligible = [sid for sid in zone.store_ids if engine.store_owner[sid] != -1]
        total_rating = sum(engine.store_rating[sid] for sid in eligible)
        own_rating = sum(engine.store_rating[sid] for sid in eligible
                         if engine.store_owner[sid] == candidate_seat)
        if total_rating > 0 and own_rating > 0:
            zone_shares.append(own_rating / total_rating)
    return {"seed": seed, "bot": bot_name, "net_worth": worth, "revenue": engine.teams[candidate_seat].total_revenue,
            "auction_spent": auction_spent, "rank": rank, "qualified": bool(stores), "stores": stores,
            "store_value": round(store_value, 2), "overlapping_pair": overlaps,
            "max_zone_market_share": max(zone_shares, default=0.0)}


def summarize(rows: list[dict]) -> dict:
    worth = [r["net_worth"] for r in rows]
    return {
        "games": len(rows),
        "mean_net_worth": round(st.mean(worth)),
        "median_net_worth": round(st.median(worth)),
        "p25_net_worth": round(st.quantiles(worth, n=4, method="inclusive")[0]),
        "mean_revenue": round(st.mean(r["revenue"] for r in rows)),
        "mean_auction_spent": round(st.mean(r["auction_spent"] for r in rows)),
        "mean_rank": round(st.mean(r["rank"] for r in rows), 3),
        "qualification_rate": round(st.mean(r["qualified"] for r in rows), 4),
        "mean_store_count": round(st.mean(len(r["stores"]) for r in rows), 3),
        "mean_store_value": round(st.mean(r["store_value"] for r in rows), 2),
        "overlapping_pair_rate": round(st.mean(r["overlapping_pair"] for r in rows), 4),
        "mean_max_zone_market_share": round(st.mean(r["max_zone_market_share"] for r in rows), 4),
    }


def paired_diff(candidate: list[dict], baseline: list[dict]) -> dict:
    by_seed = {r["seed"]: r["net_worth"] for r in baseline}
    diffs = [r["net_worth"] - by_seed[r["seed"]] for r in candidate]
    mean = st.mean(diffs)
    half = 1.96 * st.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
    return {"mean_net_worth_delta": round(mean), "ci95": round(half)}


def evaluate(pool: Pool, bot: str, settings: dict, seeds: range, ticks: int) -> list[dict]:
    jobs = [(bot, settings, seed, ticks) for seed in seeds]
    return pool.map(play, jobs, chunksize=1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--screen-games", type=int, default=100)
    parser.add_argument("--search-games", type=int, default=50)
    parser.add_argument("--validation-games", type=int, default=400)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started = time.time()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    all_results = {"ticks": args.ticks, "target_median_net_worth": 3_500_000, "strategy_runs": {}}

    with Pool(args.workers) as pool:
        screen_seeds = range(500_000, 500_000 + args.screen_games)
        baseline = evaluate(pool, "winner", {}, screen_seeds, args.ticks)
        all_results["winner_baseline"] = summarize(baseline)
        print(f"winner baseline: {all_results['winner_baseline']}", flush=True)

        chosen = {"winner": {"settings": {}, "screen": baseline, "screen_summary": summarize(baseline)}}
        for bot in BOT_NAMES[1:]:
            options = []
            for idx, settings in enumerate(SEARCH[bot]):
                rows = evaluate(pool, bot, settings,
                                range(600_000, 600_000 + args.search_games), args.ticks)
                summary = summarize(rows)
                options.append({"settings": settings, "summary": summary, "rows": rows})
                print(f"{bot} option {idx + 1}/{len(SEARCH[bot])}: {settings} {summary}", flush=True)
            best = max(options, key=lambda x: (x["summary"]["median_net_worth"],
                                               x["summary"]["qualification_rate"],
                                               x["summary"]["mean_net_worth"]))
            chosen[bot] = {"settings": best["settings"], "screen": best["rows"],
                           "screen_summary": best["summary"],
                           "parameter_screen": [{k: v for k, v in o.items() if k != "rows"} for o in options]}

        # Validate baseline and each strategy on the same unused seeds.
        validation_seeds = range(1_000_000, 1_000_000 + args.validation_games)
        validation_baseline = evaluate(pool, "winner", {}, validation_seeds, args.ticks)
        validated = {}
        for bot, choice in chosen.items():
            rows = validation_baseline if bot == "winner" else evaluate(
                pool, bot, choice["settings"], validation_seeds, args.ticks)
            validated[bot] = {"settings": choice["settings"], "summary": summarize(rows),
                              "vs_winner": paired_diff(rows, validation_baseline), "rows": rows}
            print(f"validation {bot}: {validated[bot]['summary']}", flush=True)

    winner_validation = validated["winner"]["summary"]
    for bot, report in validated.items():
        delta = report["vs_winner"]
        report["vs_winner"] = {
            "median_net_worth_delta": report["summary"]["median_net_worth"] - winner_validation["median_net_worth"],
            "mean_net_worth_delta": delta["mean_net_worth_delta"],
            "mean_delta_ci95": delta["ci95"],
        }
        all_results["strategy_runs"][bot] = {
            "settings": report["settings"], "validation": report["summary"], "vs_winner": report["vs_winner"],
            "screen": chosen[bot]["screen_summary"],
            "parameter_screen": chosen[bot].get("parameter_screen", []),
            "meets_median_target": report["summary"]["median_net_worth"] >= 3_500_000,
            "store_examples": [r["stores"] for r in report["rows"][:20]],
        }
    all_results["runtime_seconds"] = round(time.time() - started, 1)
    all_results["winner"] = max(all_results["strategy_runs"],
                                key=lambda b: all_results["strategy_runs"][b]["validation"]["median_net_worth"])
    output.write_text(json.dumps(all_results, indent=2) + "\n")
    report = [
        "# 500 tick zone-control search", "",
        "Evaluation uses the fixed captured practice map and 20 teams. The parameter screen maximizes training-seed median net worth; each selected setting is then evaluated on the same unused validation seeds as `winner`.",
        "", "Success threshold: held-out **median net worth ≥ 3,500,000**. Mean is reported as a companion metric.",
        "", "| Candidate | Median net worth | Mean net worth | P25 | Mean revenue | Auction spend | Rank | Qualified | Overlap rate | Max zone share | Median Δ | Mean Δ ± 95% CI | Target |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for bot, row in sorted(all_results["strategy_runs"].items(),
                           key=lambda item: item[1]["validation"]["median_net_worth"], reverse=True):
        s, d = row["validation"], row["vs_winner"]
        report.append(
            f"| `{bot}` | {s['median_net_worth']:,} | {s['mean_net_worth']:,} | {s['p25_net_worth']:,} | "
            f"{s['mean_revenue']:,} | {s['mean_auction_spent']:,} | {s['mean_rank']:.2f} | "
            f"{s['qualification_rate']:.1%} | {s['overlapping_pair_rate']:.1%} | "
            f"{s['mean_max_zone_market_share']:.1%} | {d['median_net_worth_delta']:+,} | "
            f"{d['mean_net_worth_delta']:+,} ± {d['mean_delta_ci95']:,} | "
            f"{'yes' if row['meets_median_target'] else 'no'} |"
        )
    report += ["", f"Winner by held-out median: `{all_results['winner']}`.", "",
               "The table does not guarantee a 3.5M result. If no candidate reaches the threshold, the top row is the best observed variant and the gap remains open.", "",
               "## Selected settings", ""]
    for bot, row in all_results["strategy_runs"].items():
        report.append(f"- `{bot}`: `{json.dumps(row['settings'], sort_keys=True)}`")
    report.append("")
    output.with_suffix(".md").write_text("\n".join(report))
    print(json.dumps({"winner": all_results["winner"], "runtime_seconds": all_results["runtime_seconds"],
                      "summary": {b: r["validation"] for b, r in all_results["strategy_runs"].items()}}, indent=2),
          flush=True)


if __name__ == "__main__":
    main()
