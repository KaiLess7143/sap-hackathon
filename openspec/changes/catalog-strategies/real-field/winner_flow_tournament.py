"""Run a labelled 20-bot tournament to inspect Winner's live auction flow.

Example:
    python -m openspec.changes.catalog-strategies.real-field.winner_flow_tournament \
      --games 20 --ticks 500 --step-ms 50 --out runs/results/winner-flow/report.json

Every seat has a distinct bot/configuration. Winner parameter variants compete
against several independent snipe policies and catalog strategies. The virtual
auction clock advances in 50 ms slices; this models decision timing, not network
latency or delivery jitter on the Java server.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.live_styles import Diana, Winner
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rules import GameRules

ROOT = Path(__file__).resolve().parents[4]
REAL_FIELD = ROOT / "openspec/changes/catalog-strategies/real-field"

# The first five are explicitly named Winner policy variants, not duplicate
# instances. The rest are unique strategies with multiple live snipers present.
ROSTER = [
    ("winner_current", "winner", {}),
    ("winner_small_step", "winner", {"live_step": 750, "live_last_step": 750}),
    ("winner_large_step", "winner", {"live_step": 2500, "live_last_step": 1500}),
    ("winner_early_window", "winner", {"live_window_ms": 2250, "live_last_ms": 500}),
    ("winner_tight_window", "winner", {"live_window_ms": 1000, "live_last_ms": 250}),
    ("diana", "diana", {}),
    ("apex", "apex", {}),
    ("playbot_smart", "playbot_smart", {}),
    ("sniper", "sniper", {}),
    ("sniper_t500", "sniper_t500", {}),
    ("adaptive_snipe", "adaptive_snipe", {}),
    ("adaptive_snipe_t500", "adaptive_snipe_t500", {}),
    ("adaptive_incremental", "adaptive_inc", {}),
    ("monopoly_hunter", "monopoly_hunter", {}),
    ("bigzone_fighter", "bigzone_fighter", {}),
    ("rival_reader", "rival_reader", {}),
    ("queue_jumper_t500", "queue_jumper_t500", {}),
    ("bargain_hunter_t500", "bargain_hunter_t500", {}),
    ("two_store", "two_store", {}),
    ("value_aggressive", "value_aggr", {}),
]


def build_bot(label: str, style: str, settings: dict, team_id: int):
    bot = (Diana if style == "diana" else Winner)(team_id) if style in ("winner", "diana") else STYLES[style](team_id)
    if settings:
        bot.cfg.update(settings)
    if style == "winner":
        # Activate Winner's 1.5 s / 350 ms stepped live bidding path.
        bot.configure_open_bidding(True, ())
    elif style == "diana":
        # Diana retains her own single late snipe window (650 ms).
        bot.configure_open_bidding(True, ())
    return bot


def play_tournament_game(engine: Engine, bots: list, rng: random.Random, step_ms: int) -> None:
    while engine.phase == AUCTION:
        order = list(bots)
        rng.shuffle(order)
        requests = []
        for bot in order:
            store, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store)
            if auction is not None and amount is not None:
                requests.append((bot.team_id, auction.id, amount))
        rng.shuffle(requests)
        for team_id, round_id, amount in requests:
            engine.submit_bid(team_id, round_id, amount)
        engine.advance_auction(step_ms)
    while engine.phase == PLAYING:
        order = list(bots)
        rng.shuffle(order)
        for bot in order:
            bot.act_playing(engine)
        engine.step_tick()


def map_snapshots() -> list[dict]:
    maps = json.loads((REAL_FIELD / "real_maps.json").read_text())
    maps.append(json.loads((REAL_FIELD / "map.json").read_text()))
    return maps


def run_one(seed: int, ticks: int, step_ms: int, snapshots: list[dict], game_index: int) -> dict:
    rng = random.Random(seed)
    snapshot = snapshots[game_index % len(snapshots)]
    engine = Engine(load_runtime_map(snapshot), list(range(len(ROSTER))), starting_balance=100_000,
                    playing_ticks=ticks, rng=random.Random(rng.getrandbits(32)),
                    rules=GameRules(auction_round_duration_ms=10_000))
    # Rotate seats so no named bot keeps the same id or auction-order advantage.
    bots, labels_by_team = [], {}
    for roster_ix, (label, style, settings) in enumerate(ROSTER):
        team_id = (roster_ix + game_index) % len(ROSTER)
        bot = build_bot(label, style, settings, team_id)
        bots.append(bot)
        labels_by_team[team_id] = label
    play_tournament_game(engine, bots, rng, step_ms)

    worths = {tid: engine.net_worth(tid) for tid in engine.teams}
    ordered = sorted(worths.values(), reverse=True)
    store_values = {
        sid: sum(engine.map.zones[z].population / max(1, len(engine.map.zones[z].store_ids))
                 for z in store.zone_ids)
        for sid, store in enumerate(engine.map.stores)
    }
    sorted_values = sorted((v for v in store_values.values() if v > 0), reverse=True)
    results = []
    for team_id, label in sorted(labels_by_team.items(), key=lambda item: item[1]):
        team = engine.teams[team_id]
        won_rounds = [r for r in engine.auction_rounds.values() if r.winner and r.winner[0] == team_id]
        own_bids = [(r, b) for r in engine.auction_rounds.values() for b in r.bids if b.team_id == team_id]
        participating_rounds = [r for r in engine.auction_rounds.values()
                                if any(b.team_id == team_id for b in r.bids)]
        contested = [r for r in participating_rounds if len({b.team_id for b in r.bids}) > 1]
        contested_wins = [r for r in won_rounds if len({b.team_id for b in r.bids}) > 1]
        store_ranks = [1 + sum(other > store_values[r.store_id] for other in sorted_values)
                       for r in won_rounds]
        winning_bid_left = []
        for r in won_rounds:
            last_own = next((b for b in reversed(r.bids) if b.team_id == team_id), None)
            if last_own:
                winning_bid_left.append(r.ends_at_ms - last_own.timestamp_ms)
        results.append({
            "bot": label,
            "team_id": team_id,
            "rank": 1 + sum(value > worths[team_id] for value in worths.values()),
            "net_worth": worths[team_id],
            "balance": team.balance,
            "revenue": team.total_revenue,
            "qualified": bool(team.owned_stores),
            "stores": len(team.owned_stores),
            "store_value_rank_mean": statistics.mean(store_ranks) if store_ranks else None,
            "auction_spend": sum(r.winner[1] for r in won_rounds),
            "accepted_bids": len(own_bids),
            "bids_last_1500ms": sum(r.ends_at_ms - b.timestamp_ms <= 1500 for r, b in own_bids),
            "bids_last_700ms": sum(r.ends_at_ms - b.timestamp_ms <= 700 for r, b in own_bids),
            "contested_rounds": len(contested),
            "contested_wins": len(contested_wins),
            "winning_bid_ms_before_end_median": statistics.median(winning_bid_left) if winning_bid_left else None,
        })
    return {"seed": seed, "map_index": game_index % len(snapshots), "teams": results}


def aggregate(games: list[dict]) -> list[dict]:
    grouped = defaultdict(list)
    for game in games:
        for row in game["teams"]:
            grouped[row["bot"]].append(row)
    out = []
    for label, rows in grouped.items():
        def mean(key):
            values = [r[key] for r in rows if r[key] is not None]
            return statistics.mean(values) if values else None
        out.append({
            "bot": label,
            "games": len(rows),
            "mean_net_worth": mean("net_worth"),
            "median_net_worth": statistics.median(r["net_worth"] for r in rows),
            "mean_rank": mean("rank"),
            "wins": sum(r["rank"] == 1 for r in rows),
            "top3_rate": sum(r["rank"] <= 3 for r in rows) / len(rows),
            "qualification_rate": mean("qualified"),
            "mean_stores": mean("stores"),
            "mean_store_value_rank": mean("store_value_rank_mean"),
            "mean_auction_spend": mean("auction_spend"),
            "mean_balance": mean("balance"),
            "mean_revenue": mean("revenue"),
            "mean_accepted_bids": mean("accepted_bids"),
            "mean_bids_last_1500ms": mean("bids_last_1500ms"),
            "mean_bids_last_700ms": mean("bids_last_700ms"),
            "mean_contested_rounds": mean("contested_rounds"),
            "mean_contested_wins": mean("contested_wins"),
            "median_winning_bid_ms_before_end": statistics.median(
                r["winning_bid_ms_before_end_median"] for r in rows
                if r["winning_bid_ms_before_end_median"] is not None
            ) if any(r["winning_bid_ms_before_end_median"] is not None for r in rows) else None,
        })
    return sorted(out, key=lambda row: (row["mean_rank"], -row["mean_net_worth"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--step-ms", type=int, default=50)
    parser.add_argument("--first-seed", type=int, default=990_000)
    parser.add_argument("--out", type=Path, default=Path("runs/results/winner-flow/report.json"))
    args = parser.parse_args()
    if args.games < 1 or args.ticks < 1 or args.step_ms < 1:
        parser.error("games, ticks, and step-ms must all be positive")
    if len(ROSTER) != 20 or len({name for name, _, _ in ROSTER}) != 20:
        raise RuntimeError("the field must contain 20 uniquely named bots")
    snapshots = map_snapshots()
    games = [run_one(args.first_seed + i, args.ticks, args.step_ms, snapshots, i)
             for i in range(args.games)]
    report = {
        "scope": "20 distinct named strategies; 5 Winner parameter variants compete with live snipers",
        "ticks": args.ticks,
        "games": args.games,
        "step_ms": args.step_ms,
        "first_seed": args.first_seed,
        "roster": [{"label": label, "style": style, "settings": settings} for label, style, settings in ROSTER],
        "aggregate": aggregate(games),
        "games_detail": games,
        "limits": [
            "virtual game engine; no Java HTTP transport or network latency",
            "auction decisions checked every step-ms; engine closes rounds on its 250 ms poll cadence",
            "real-game-derived maps only; opponents are distinct rule bots, not human action replays",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(args.out), "ticks": args.ticks, "games": args.games,
                      "step_ms": args.step_ms, "aggregate": report["aggregate"]}, indent=2))


if __name__ == "__main__":
    main()
