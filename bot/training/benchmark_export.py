"""Export a reproducible 20-player benchmark for every fixed candidate.

This command only runs the local simulator.  It never starts PPO training.
Each game contains the 19 requested candidates plus one explicitly labelled
``control_strong_aux`` seat so that the simulator has twenty teams.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

import torch

from .checkpoint import map_fingerprint, validate_checkpoint
from .compare import ExpertBot, PolicyBot, competitive_score
from .env import ActionSpaceSizes, apply_playing_action, bid_from_auction_action, encode_observation
from .policy import SpiceRushPolicy, sample_action
from .simulator.engine import AUCTION, PLAYING, Engine
from .simulator.heuristic_bot import HeuristicBot, VARIED_CONFIGS
from .simulator.map_loader import load_map
from .simulator.rival_styles import STYLES
from .simulator.rules import GameRules
from .simulator.strong_bot import StrongBot


STYLE_NAMES = ["strong", "adaptive", "high_bidder", "price_cutter",
               "supplier_hoarder", "multi_supplier", "style_switcher", "sloppy"]
HEURISTIC_NAMES = [f"heuristic_H{i}" for i in range(1, 8)]
ROSTER_NAMES = STYLE_NAMES + HEURISTIC_NAMES + [
    "PPO40", "PPO_storefirst100", "discrete_expert", "strong_direct"
]
AUXILIARY_NAME = "control_strong_aux"


def _policy(path: str, game_map, device: str) -> SpiceRushPolicy:
    state = torch.load(path, map_location=device)
    validate_checkpoint(state)
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    validate_checkpoint(state, sizes=sizes, game_map=game_map)
    policy = SpiceRushPolicy(sizes).to(device)
    policy.load_state_dict(state["policy"])
    policy.eval()
    return policy


def _make_controller(name: str, team_id: int, policies: dict[str, SpiceRushPolicy], device: str):
    if name in policies:
        return PolicyBot(team_id, policies[name], device)
    if name == "discrete_expert":
        return ExpertBot(team_id)
    if name in STYLES:
        return STYLES[name](team_id)
    if name == "strong_direct" or name == AUXILIARY_NAME:
        return StrongBot(team_id)
    if name.startswith("heuristic_H"):
        index = int(name.removeprefix("heuristic_H")) - 1
        return HeuristicBot(team_id, VARIED_CONFIGS[index])
    raise ValueError(f"unknown candidate {name}")


def run_game(game_map, game_cfg: dict, seed: int, names: list[str], device: str,
             policies: dict[str, SpiceRushPolicy], map_meta: dict) -> list[dict]:
    rng = random.Random(seed)
    shuffled = list(names)
    rng.shuffle(shuffled)
    team_ids = list(range(20))
    controllers = [_make_controller(name, team_id, policies, device)
                   for team_id, name in zip(team_ids, shuffled)]
    engine = Engine(game_map, team_ids,
                    starting_balance=game_cfg["starting_balance"],
                    playing_ticks=game_cfg["playing_ticks"], rng=rng,
                    rules=GameRules(**game_cfg.get("rules", {})))
    while engine.phase == AUCTION:
        requests = []
        for controller in controllers:
            if hasattr(controller, "decide_auction"):
                sid, amount = controller.decide_auction(engine)
            else:
                open_rounds = engine.open_rounds
                if not open_rounds:
                    continue
                auction = rng.choice(open_rounds)
                sid = auction.store_id
                amount = controller.decide_bid(engine, sid)
            auction = engine.round_for_store(sid)
            if auction is not None:
                requests.append((controller.team_id, auction.id, amount))
        rng.shuffle(requests)
        for team_id, auction_id, amount in requests:
            if amount is not None:
                engine.submit_bid(team_id, auction_id, amount)
        engine.advance_auction(game_cfg.get("auction_decision_ms", 500))
    while engine.phase == PLAYING:
        order = list(controllers)
        rng.shuffle(order)
        for controller in order:
            controller.act_playing(engine)
        engine.step_tick()

    raw = {team_id: float(engine.net_worth(team_id)) for team_id in team_ids}
    final_cash = {team_id: float(engine.teams[team_id].balance) for team_id in team_ids}
    inventory_units = {
        team_id: sum(engine.store_stock[sid] for sid in engine.teams[team_id].owned_stores)
        for team_id in team_ids}
    inventory_value = {team_id: inventory_units[team_id] * engine._min_supplier_price
                       for team_id in team_ids}
    contract_refund = {
        team_id: sum(c.cancellation_value(engine.tick, engine.rules.contract_cancel_penalty_percent)
                     for c in engine.teams[team_id].contracts.values())
        for team_id in team_ids}
    auction_spend = {team_id: sum(r.winner[1] for r in engine.auction_rounds.values()
                                  if r.winner and r.winner[0] == team_id)
                     for team_id in team_ids}
    total_revenue = {team_id: float(engine.teams[team_id].total_revenue) for team_id in team_ids}
    for team_id in team_ids:
        if final_cash[team_id] + inventory_value[team_id] + contract_refund[team_id] != raw[team_id]:
            raise AssertionError(f"Net-worth breakdown does not reconcile for team {team_id}")
    qualified = {team_id: engine.classification(team_id) is None for team_id in team_ids}
    ranks = {team_id: 1 + sum((qualified[other], raw[other]) >=
                              (qualified[team_id], raw[team_id])
                              for other in team_ids if other != team_id)
             for team_id in team_ids}
    rows = []
    for team_id, name in zip(team_ids, shuffled):
        rows.append({
            "seed": seed, "team_id": team_id, "seat": team_id,
            "candidate": name, "classification": engine.classification(team_id),
            "qualified": qualified[team_id],
            "team_store_count": len(engine.teams[team_id].owned_stores),
            "net_worth": raw[team_id],
            "final_cash": final_cash[team_id],
            "inventory_units": inventory_units[team_id],
            "inventory_value": inventory_value[team_id],
            "contract_refund_value": contract_refund[team_id],
            "auction_spend": auction_spend[team_id],
            "total_revenue": total_revenue[team_id],
            "competitive_score": competitive_score(raw[team_id], qualified[team_id]),
            "rank": ranks[team_id],
            **map_meta,
        })
    return rows


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def aggregate(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[(row["map_id"], row["candidate"])].append(row)
    result = []
    for (map_id, candidate), values in sorted(groups.items()):
        if not values:
            continue
        worth = [float(row["net_worth"]) for row in values]
        result.append({
            "map_id": map_id, "candidate": candidate, "games": len(values),
            "mean_net_worth": statistics.mean(worth),
            "std_net_worth": statistics.pstdev(worth),
            "mean_final_cash": statistics.mean(float(row["final_cash"]) for row in values),
            "median_final_cash": statistics.median(float(row["final_cash"]) for row in values),
            "min_final_cash": min(float(row["final_cash"]) for row in values),
            "max_final_cash": max(float(row["final_cash"]) for row in values),
            "mean_inventory_value": statistics.mean(float(row["inventory_value"]) for row in values),
            "mean_contract_refund_value": statistics.mean(float(row["contract_refund_value"]) for row in values),
            "mean_auction_spend": statistics.mean(float(row["auction_spend"]) for row in values),
            "mean_total_revenue": statistics.mean(float(row["total_revenue"]) for row in values),
            "mean_competitive_score": statistics.mean(float(row["competitive_score"]) for row in values),
            "mean_rank": statistics.mean(float(row["rank"]) for row in values),
            "qualification_rate": statistics.mean(bool(row["qualified"]) for row in values),
            "mean_store_count": statistics.mean(int(row["team_store_count"]) for row in values),
        })
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, help="PPO40 checkpoint")
    parser.add_argument("--storefirst-checkpoint", required=True)
    parser.add_argument("--checkpoint-label", default="PPO40")
    parser.add_argument("--storefirst-label", default="PPO_storefirst100")
    parser.add_argument("--episodes", type=int, default=5)
    parser.add_argument("--seed", type=int, default=20263000)
    parser.add_argument("--output-dir", default="svai/benchmark")
    parser.add_argument("--map", default=None, help="map directory or runtime snapshot (default map)")
    parser.add_argument("--auction-decision-ms", type=int, default=500,
                        help="simulated bot decision cadence; default server cooldown is 500 ms")
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"))
    args = parser.parse_args()
    if args.episodes < 1:
        parser.error("--episodes must be positive")
    device = args.device if args.device == "cuda" and torch.cuda.is_available() else "cpu"
    game_map = load_map(args.map)
    map_path = args.map or "bot/training/maps/default"
    populations = [zone.population for zone in game_map.zones]
    supplier_prices = [supplier.price_per_unit for supplier in game_map.suppliers]
    map_meta = {
        "map_id": Path(map_path).stem if args.map else "default",
        "map_name": Path(map_path).name if args.map else "default",
        "map_fingerprint": map_fingerprint(game_map),
        "zone_count": len(game_map.zones),
        "zone_population_min": min(populations),
        "zone_population_mean": statistics.mean(populations),
        "zone_population_max": max(populations),
        "map_store_count": len(game_map.stores),
        "single_zone_store_count": sum(len(store.zone_ids) == 1 for store in game_map.stores),
        "multi_zone_store_count": sum(len(store.zone_ids) >= 2 for store in game_map.stores),
        "suppliers_count": len(game_map.suppliers),
        "supplier_total_capacity": sum(supplier.capacity_per_tick for supplier in game_map.suppliers),
        "supplier_price_min": min(supplier_prices),
        "supplier_price_mean": statistics.mean(supplier_prices),
        "supplier_price_max": max(supplier_prices),
    }
    store_locations = [{
        "store_id": store.id,
        "store_name": store.name,
        "zones": [{"zone_id": zone_id,
                   "zone_name": game_map.zones[zone_id].name,
                   "population": game_map.zones[zone_id].population}
                  for zone_id in store.zone_ids],
        "zone_count": len(store.zone_ids),
        "covered_population": sum(game_map.zones[zone_id].population for zone_id in store.zone_ids),
        "shelf_capacity": store.shelf_capacity,
    } for store in game_map.stores]
    primary = torch.load(args.checkpoint, map_location=device)
    validate_checkpoint(primary)
    game_cfg = dict(primary["config"]["game"])
    game_cfg["auction_decision_ms"] = args.auction_decision_ms
    policies = {
        args.checkpoint_label: _policy(args.checkpoint, game_map, device),
        args.storefirst_label: _policy(args.storefirst_checkpoint, game_map, device),
    }
    roster = [n for n in ROSTER_NAMES if n not in ("PPO40", "PPO_storefirst100")]
    all_names = roster + [args.checkpoint_label, args.storefirst_label, AUXILIARY_NAME]
    rows = []
    for episode in range(args.episodes):
        rows.extend(run_game(game_map, game_cfg, args.seed + episode, all_names, device, policies, map_meta))
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    fields = ["seed", "team_id", "seat", "candidate", "classification", "qualified",
              "team_store_count", "net_worth", "final_cash", "inventory_units",
              "inventory_value", "contract_refund_value", "auction_spend", "total_revenue",
              "competitive_score", "rank",
              "map_id", "map_name", "map_fingerprint", "zone_count",
              "zone_population_min", "zone_population_mean", "zone_population_max",
              "map_store_count", "single_zone_store_count", "multi_zone_store_count",
              "suppliers_count", "supplier_total_capacity", "supplier_price_min",
              "supplier_price_mean", "supplier_price_max"]
    # ``store_count`` above is the per-team count; use the map-specific field
    # name in CSV metadata to avoid ambiguity.
    write_csv(output / "games.csv", rows, fields)
    (output / "games.json").write_text(json.dumps(rows, indent=2))
    (output / "map_stores.json").write_text(json.dumps(store_locations, indent=2))
    summary = aggregate(rows)
    write_csv(output / "aggregate.csv", summary, list(summary[0]))
    (output / "aggregate.json").write_text(json.dumps(summary, indent=2))
    print(f"wrote {len(rows)} team rows across {args.episodes} games to {output}")


if __name__ == "__main__":
    main()
