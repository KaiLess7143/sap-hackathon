#!/usr/bin/env python3
"""Summarize complete 500-tick live games into conservative auction-budget candidates.

Reads only runs/live and writes an observational report, CSV, and parameter-tree JSON to svai/.
It never contacts the game server, reads credentials, or changes bot behavior.
"""
from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs" / "live"
OUT = ROOT / "svai"
BOT_NAMES = {"winner", "apex", "climber", "climber_old"}


def read_jsonl(path: Path):
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                yield json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue


def summary_info(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    def field(name):
        m = re.search(rf"^- {re.escape(name)}: (.+)$", text, re.M)
        return m.group(1).strip() if m else ""
    outcome = field("outcome")
    if outcome != "finished":
        return None
    m = re.search(r"## Final leaderboard\s*```\s*(\[.*?\])\s*```", text, re.S)
    if not m:
        return None
    try:
        board = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
    if not board or any(int(r.get("score", 0) or 0) == 0 for r in board):
        return None
    return {"text": text, "board": board, "score": field("final score"), "rank": field("final score").split("rank:")[-1].strip() if "rank:" in field("final score") else ""}


def percentile(values, x):
    if not values:
        return None
    return 100.0 * sum(v <= x for v in values) / len(values)


def inspect_run(summary_path: Path):
    folder = summary_path.parent
    events_path = folder / "events.jsonl"
    http_path = folder / "http.jsonl"
    start = next((e for e in read_jsonl(events_path) if e.get("kind") == "start"), None)
    if not start:
        return None
    # Copy only whitelisted non-secret fields. Never serialize the raw start event.
    args = start.get("args") or {}
    bot = str(args.get("bot", "")).replace("rule:", "")
    ticks = args.get("playing_ticks")
    if ticks != 500 or bot not in BOT_NAMES:
        return None
    summary = summary_info(summary_path)
    if not summary:
        return None
    state = None
    team = ""
    for row in read_jsonl(http_path):
        if row.get("path") == "/game/state" and isinstance(row.get("reply"), dict):
            state = state or row["reply"]
        if row.get("path") == "/teams/me" and isinstance(row.get("reply"), dict):
            team = (row["reply"].get("teamName") or row["reply"].get("displayName") or team)
    if not state or not team:
        # Older summaries sometimes include the team in their summary header.
        m = re.search(r"^- bot: .*? team: (.*?)  game:", summary["text"], re.M)
        team = team or (m.group(1).strip() if m else "")
    if not team:
        return None
    score_row = next((r for r in summary["board"] if r.get("teamName") == team), None)
    if not score_row:
        return None
    starting_cash = (state.get("auctionSettings") or {}).get("startingBalance", 100_000)
    zones = {str(z.get("id")): z for z in state.get("zones", [])}
    stores = {str(s.get("id")): s for s in state.get("stores", [])}
    zone_stores = {str(z.get("id")): [str(s) for s in z.get("storeIds", [])] for z in state.get("zones", [])}
    values = {}
    for sid, store in stores.items():
        zs = [zid for zid, members in zone_stores.items() if sid in members]
        values[sid] = sum(float(zones[zid].get("population", 0)) / max(1, len(zone_stores[zid]))
                          for zid in zs if zid in zones)
    all_values = sorted(values.values())
    # Closed records are unioned across all bot captures later; this holds this run's unique view.
    closed = {}
    for row in read_jsonl(events_path):
        if row.get("kind") != "event" or row.get("event") != "auction":
            continue
        data = row.get("parsed") or {}
        if data.get("status") != "CLOSED":
            continue
        rid = data.get("roundId")
        if rid is None:
            continue
        name = data.get("storeName", "")
        sid = next((sid for sid, s in stores.items() if s.get("name") == name), None)
        zone_names = data.get("zoneNames") or []
        zone_ids = [str(z.get("id")) for z in zones.values() if z.get("name") in zone_names]
        value = sum(float(zones[zid].get("population", 0)) / max(1, len(zone_stores[zid]))
                    for zid in zone_ids if zid in zones)
        closed[str(rid)] = {
            "round_id": str(rid), "store_id": sid, "store_name": name,
            "zones": zone_names, "winner": data.get("currentLeader"),
            "price": int(data.get("currentHighBid") or 0), "value": value,
            "store_percentile": percentile(all_values, value), "status": data.get("winOutcome"),
        }
    # Summary identity uses final scores/revenues, not a local timestamp, so resume folders deduplicate.
    signature = tuple(sorted((str(r.get("teamName")), int(r.get("score", 0) or 0),
                              int(r.get("totalRevenue", 0) or 0)) for r in summary["board"]))
    map_signature = (int(state.get("mapId", -1)),
                     tuple(sorted((str(s.get("id")), str(s.get("name"))) for s in state.get("stores", []))),
                     tuple(sorted((str(z.get("id")), float(z.get("population", 0)),
                                   tuple(sorted(str(s) for s in z.get("storeIds", [])))
                                   ) for z in state.get("zones", []))))
    game_id = str(args.get("game") or state.get("gameName") or folder.name.split("-")[0])
    return {
        "folder": folder,
        "bot": "climber" if bot == "climber_old" else bot,
        "team": team,
        "game_signature": signature,
        "map_signature": map_signature,
        "game_id": game_id,
        "state": state,
        "starting_cash": int(starting_cash),
        "board": summary["board"],
        "own_score": int(score_row.get("score", 0) or 0),
        "own_revenue": int(score_row.get("totalRevenue", 0) or 0),
        "rank": next((i for i, r in enumerate(summary["board"], 1) if r.get("teamName") == team), None),
        "stores": stores,
        "values": values,
        "closed": closed,
    }


def load_games():
    by_game = {}
    for summary_path in sorted(RUNS.glob("*/summary.md")):
        run = inspect_run(summary_path)
        if not run:
            continue
        # A same-name/practice game can recur with a new map and even a coincidentally similar board.
        key = (run["game_signature"], run["map_signature"])
        game = by_game.setdefault(key, {"game_id": run["game_id"], "signature": key,
                                        "state": run["state"], "starting_cash": run["starting_cash"],
                                        "board": run["board"], "bots": {}, "auctions": {}})
        game["auctions"].update(run["closed"])
        # Pick the most complete duplicate record for one bot/team.
        bkey = (run["bot"], run["team"])
        old = game["bots"].get(bkey)
        if old is None or len(run["closed"]) > len(old["closed"]):
            game["bots"][bkey] = run
    complete = []
    for game in by_game.values():
        store_count = len(game["state"].get("stores", []))
        min_auctions = max(20, math.ceil(store_count * .70))
        if len(game["auctions"]) >= min_auctions:
            game["auction_coverage"] = len(game["auctions"])
            complete.append(game)
    return complete


def make_rows(games):
    rows = []
    for gi, game in enumerate(games, 1):
        auctions = list(game["auctions"].values())
        map_values = sorted(v for v in game["bots"].values() for v in v["values"].values())
        # All copies share the same map; take it from one run, not duplicated bot maps.
        run0 = next(iter(game["bots"].values()), None)
        if not run0:
            continue
        map_values = sorted(run0["values"].values())
        for (bot, team), run in game["bots"].items():
            wins = [a for a in auctions if a.get("winner") == team and a.get("price", 0) > 0]
            wins.sort(key=lambda a: int(a["round_id"]))
            spend = sum(a["price"] for a in wins)
            reserve = run["starting_cash"] - spend
            stores = [{"store": a["store_name"], "store_id": a["store_id"], "round_id": a["round_id"],
                       "price": a["price"], "value": round(a["value"], 2),
                       "map_percentile": round(percentile(map_values, a["value"]), 1)} for a in wins]
            rows.append({
                "game": f"{gi}:{game['game_id']}", "bot": bot, "team": team,
                "rank": run["rank"], "top7": bool(run["rank"] and run["rank"] <= 7),
                "score": run["own_score"], "revenue": run["own_revenue"],
                "starting_cash": run["starting_cash"], "auction_spend": spend,
                "inferred_cash_after_auction": reserve, "store_count": len(stores),
                "stores": stores,
                "store_values": [s["value"] for s in stores],
                "store_percentiles": [s["map_percentile"] for s in stores],
                "auction_rounds": [int(s["round_id"]) for s in stores],
                "winner_events_seen": len(auctions),
            })
    return rows


def q(values, p):
    vals = sorted(float(v) for v in values if v is not None)
    if not vals:
        return None
    pos = (len(vals) - 1) * p
    lo, hi = math.floor(pos), math.ceil(pos)
    return round(vals[lo] + (vals[hi] - vals[lo]) * (pos - lo), 2)


def tree_and_report(rows, games, stamp):
    by_bot = defaultdict(list)
    for row in rows:
        by_bot[row["bot"]].append(row)
    bot_stats = {}
    for bot in ("winner", "apex", "climber"):
        rs = by_bot.get(bot, [])
        spends = [r["auction_spend"] for r in rs]
        cash = [r["inferred_cash_after_auction"] for r in rs]
        store_count = [r["store_count"] for r in rs]
        productive_two = [r for r in rs if r["store_count"] == 2 and all(v >= 50 for v in r["store_values"])]
        bot_stats[bot] = {
            "games": len(rs), "top7_count": sum(r["top7"] for r in rs),
            "top7_rate": round(100 * sum(r["top7"] for r in rs) / len(rs), 1) if rs else None,
            "median_rank": q([r["rank"] for r in rs], .5),
            "median_score": q([r["score"] for r in rs], .5),
            "median_auction_spend": q(spends, .5),
            "median_inferred_cash_after_auction": q(cash, .5),
            "median_store_count": q(store_count, .5),
            "two_stores_value_at_least_50_count": len(productive_two),
            "two_stores_value_at_least_50_top7_count": sum(r["top7"] for r in productive_two),
            "store_value_percentile_median": q([p for r in rs for p in r["store_percentiles"]], .5),
            "store_value_percentile_p25_p75": [q([p for r in rs for p in r["store_percentiles"]], .25),
                                                q([p for r in rs for p in r["store_percentiles"]], .75)],
        }
    all_completed = len(games)
    candidate_tree = {
        "label": "conservative observational candidates; not validated improvements",
        "objective": "top-7 finish while acquiring two productive stores and retaining 10k-30k inferred post-auction float",
        "map_scaling": "Use each map's store-value percentile (value=sum(zone population / stores in zone)); do not use fixed population cutoffs.",
        "nodes": [
            {"if": {"owned_stores": 0, "store_map_percentile": [55, 85]},
             "candidate": {"first_bid_cap_share_start_cash": [0.60, 0.75],
                           "reserve_for_second_store_and_float_share_start_cash": [0.25, 0.40]},
             "evidence": "Hypothesis inspired by the requested balanced two-store plan; observational logs cannot establish causal benefit."},
            {"if": {"owned_stores": 0, "store_map_percentile": [85, 100], "remaining_comparable_stores": 0},
             "candidate": {"first_bid_cap_share_start_cash": [0.70, 0.85],
                           "hard_minimum_operating_float": [10000, 30000]},
             "evidence": "Allow a map-relative premium only when few substitutes remain; validate on held-out games."},
            {"if": {"owned_stores": 1, "store_map_percentile": [45, 85]},
             "candidate": {"second_bid_cap": "current_balance minus 10k-30k operating float",
                           "prefer_late_snipe": True},
             "evidence": "Matches the user's late-snipe preference; no causal claim."},
            {"if": {"owned_stores": 1, "store_map_percentile": [0, 45], "rounds_remaining": {"gt": 10}},
             "candidate": {"do_not_raise_first_store_cap": True, "wait_for_map_relative_substitute": True},
             "evidence": "Avoid spending the second-store budget to defend a weak first asset."},
        ],
        "safety": {"single_dimension_per_candidate": True,
                    "preserve_baseline": True,
                    "change_one_auction_budget_dimension_at_a_time": True,
                    "required_evaluation": "paired seeds in calibrated, passive, aggressive, and real-game-replay fields; report top-7 share, rank distribution, productive two-store rate, and inferred float",
                    "minimum_evidence_before_live": "at least 100 paired games per field plus an untouched held-out real game"},
    }
    data = {"generated_at_local": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": "runs/live/*/summary.md, events.jsonl, http.jsonl; complete finished 500-tick games only",
            "complete_shared_games": all_completed,
            "observations": bot_stats,
            "parameter_tree": candidate_tree,
            "limits": ["One game appears once even when three bot logs captured it.",
                       "Inferred post-auction cash = starting balance minus closed winning bids; balance snapshots after auction are not consistently recorded.",
                       "Game outcomes are observational and opponents/maps differ; this report cannot attribute rank changes to one parameter.",
                       "Games with zero scores, unfinished summaries, non-500-tick configurations, or no final board are excluded."]}
    json_path = OUT / "auction_parameter_tree.json"
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    csv_path = OUT / f"{stamp}_auction_observations.csv"
    columns = ["game", "bot", "team", "rank", "top7", "score", "revenue", "starting_cash", "auction_spend",
               "inferred_cash_after_auction", "store_count", "store_values", "store_percentiles", "auction_rounds",
               "winner_events_seen"]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        for row in rows:
            w.writerow({k: json.dumps(row[k], ensure_ascii=False) if isinstance(row[k], (list, dict)) else row[k]
                        for k in columns})
    md_path = OUT / f"{stamp}_auction_parameter_tree.md"
    lines = [f"# Real-game auction parameter observations ({stamp})", "",
             f"Complete shared 500-tick games included: **{all_completed}**. Each game is deduplicated using the final scoreboard and exact first-snapshot map; games with fewer than 70% of map stores represented by CLOSED auction events are excluded.", "",
             "## Observed bot outcomes", "",
             "| Bot | Games | Top-7 | Median rank | Median score | Median auction spend | Inferred cash after auction | Productive two-store games |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for bot in ("winner", "apex", "climber"):
        s = bot_stats[bot]
        lines.append(f"| {bot} | {s['games']} | {s['top7_count']}/{s['games']} ({s['top7_rate']}%) | {s['median_rank']} | {s['median_score']} | {s['median_auction_spend']} | {s['median_inferred_cash_after_auction']} | {s['two_stores_value_at_least_50_count']} |")
    lines += ["", "Productive two-store is defined here as two owned stores each worth at least 50 map-relative customers/tick; this is a descriptive bucket, not proof of quality.",
              "", "## Conservative parameter tree candidate", "",
              "The tree scales store quality by percentile within the current map. It keeps first-store spend bounded and protects a late second-store snipe plus a 10k–30k operating float. The ranges below are candidate perturbations only; they are not claimed to improve scores.", "",
              "1. **No store yet; target store at map percentile 55–85:** test first-bid caps of 60%, 67.5%, and 75% of starting cash. Keep 25–40% for the second store and float.",
              "2. **No store yet; top 15% store and few comparable stores remain:** test 70%, 77.5%, and 85% caps, while preserving at least 10k–30k float.",
              "3. **One store; second target percentile 45–85:** cap at current balance less a 10k–30k float; send the bid in the late snipe window.",
              "4. **One weak store below map percentile 45 with more than 10 rounds left:** do not raise its cap; wait for a map-relative substitute.",
              "", "## Evidence and limits", "",
              "- Auction prices and winners come from CLOSED events; store value uses the first map snapshot's zone populations and each zone's number of stores.",
              "- Top-7 is ranked by the final leaderboard. Cash after auction is inferred as starting balance minus our closed auction wins; it is not an authoritative recorded balance.",
              "- Observations cannot show bids never submitted by rivals, private valuations, or why a team chose a bid. Different rosters/maps confound comparisons.",
              "- Before any live parameter update, compare baseline and one parameter dimension at a time using paired seeds on calibrated, passive, aggressive, and replay fields; require at least 100 games/field and a held-out real game.",
              "- No bot code was changed by this analysis.", "",
              f"Detailed rows: `{csv_path.relative_to(ROOT)}`. Machine-readable tree: `svai/auction_parameter_tree.json`."]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path, csv_path


def main():
    OUT.mkdir(exist_ok=True)
    games = load_games()
    rows = make_rows(games)
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M")
    paths = tree_and_report(rows, games, stamp)
    print(f"complete_shared_games={len(games)} bot_observations={len(rows)}")
    for path in paths:
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main()
