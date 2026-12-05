"""Paired, fixed-seed evaluation for rule, v5, v6 expert, and MoE candidates.

Examples::

    python -m bot.training.evaluate --participants rule:champion,rule:multi_supplier,v5:/path/PPO40.pt \
        --reference rule:champion --seed-set selection --out openspec/changes/evaluate-candidates/results/selection
    python -m bot.training.evaluate --participants rule:champion,moe:/path/model.pt \
        --reference rule:champion --seed-set held_out --final --out results/final

Held-out seeds require ``--final``. Selection and held-out seeds come from
``configs/eval/seed_sets.yaml``; candidates use the same seed in each lobby,
with a deterministic rotating seat assignment. The built-in Game loop always
uses 20 teams, 10-second auction rounds and the 500 ms server decision cadence.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

import torch
import yaml

from . import game_records, interface
from .checkpoint import validate_checkpoint
from .compare import PolicyBot
from .env import ActionSpaceSizes, apply_playing_action, bid_from_auction_action, encode_observation
from .experts.policy import ExpertPolicy
from .moe.model import MoEPolicy
from .policy import SpiceRushPolicy
from .simulator.rival_styles import STYLES
from .tournament.common import BACKGROUND_STYLES, Game, breakdown
from .tournament.run import seat_for, t_crit

LOBBIES = ("rule_heavy", "expert_heavy", "mixed", "champion_heavy")
V5_CACHE: dict[str, SpiceRushPolicy] = {}
V6_CACHE: dict[tuple[str, str], torch.nn.Module] = {}


class GreedyV5Bot(PolicyBot):
    """Deterministic v5 policy adapter; avoids sampling-order effects between candidates."""

    @torch.no_grad()
    def _act(self, engine, phase):
        obs = torch.tensor([encode_observation(engine, self.team_id)], dtype=torch.float32,
                           device=self.device)
        logits = self.policy(obs).logits
        if phase == "AUCTION":
            return {"auction_store": int(logits["auction_store"][0].argmax().item()),
                    "participate": int(logits["participate"][0].argmax().item()),
                    "bid_bucket": int(logits["bid_bucket"][0].argmax().item())}
        playing = []
        for slot in range(len(engine.teams[self.team_id].owned_stores)):
            playing.append({name: int(values[0, slot].argmax().item())
                            for name, values in logits.items()
                            if name in ("price_bucket", "contract_action", "supplier", "qty_bucket",
                                        "markup_bucket", "duration_bucket")})
        return {"playing": playing}


class V6PolicyBot:
    """Greedy v6 expert/MoE runner using the public v6 observation and action masks."""

    def __init__(self, team_id: int, kind: str, path: str):
        self.team_id, self.kind, self.path = team_id, kind, path
        key = (kind, path)
        if key not in V6_CACHE:
            if kind == "expert":
                model = ExpertPolicy.from_checkpoint(path)
            elif kind == "moe":
                model = MoEPolicy.from_checkpoint(path)
            else:
                raise ValueError(f"unsupported v6 candidate kind: {kind}")
            V6_CACHE[key] = model.eval()
        self.model = V6_CACHE[key]

    @torch.no_grad()
    def _forward(self, engine, slot: int, masks: dict[str, list[bool]]):
        obs = interface.encode(engine, self.team_id)
        flat = torch.tensor([obs.flat], dtype=torch.float32)
        slot_onehot = torch.tensor([[float(i == slot) for i in range(interface.MAX_SLOTS)]], dtype=torch.float32)
        if self.kind == "expert":
            return self.model(flat, slot_onehot)
        tokens = torch.tensor([obs.tokens], dtype=torch.float32)
        token_mask = torch.tensor([obs.token_mask], dtype=torch.bool)
        mask_tensors = {name: torch.tensor([mask], dtype=torch.bool) for name, mask in masks.items()}
        return self.model(flat, slot_onehot, tokens, token_mask, mask_tensors)

    def _choose(self, out, head: str, mask: list[bool]) -> int:
        if self.kind == "expert":
            logits = out[head][0]
        else:
            logits = out["log_probs"][head][0]
        legal = torch.tensor(mask, dtype=torch.bool)
        if not bool(legal.any()):
            return 0
        return int(logits.masked_fill(~legal, -torch.inf).argmax().item())

    def decide_auction(self, engine):
        store_mask = interface.auction_masks(engine, self.team_id)["store"]
        if not any(store_mask):
            return 0, None
        out = self._forward(engine, 0, {"store": store_mask})
        store_id = self._choose(out, "store", store_mask)
        bid_mask = interface.bid_mask(engine, self.team_id, store_id)
        out = self._forward(engine, 0, {"bid": bid_mask})
        bid = self._choose(out, "bid", bid_mask)
        if bid == 0:
            return store_id, None
        return store_id, interface.bid_amounts(engine, self.team_id, store_id)[bid]

    def act_playing(self, engine):
        owned = sorted(engine.teams[self.team_id].owned_stores)
        for slot, store_id in enumerate(owned[:interface.MAX_SLOTS]):
            masks = interface.playing_masks(engine, self.team_id, store_id)
            out = self._forward(engine, slot, masks)
            action = {
                "price": self._choose(out, "price", masks["price"]),
                "contract": self._choose(out, "contract", masks["contract"]),
                "supplier": self._choose(out, "supplier", masks["supplier"]),
                "markup": self._choose(out, "markup", masks["markup"]),
                "quantity": self._choose(out, "quantity", masks["quantity"]),
                "duration": self._choose(out, "duration", masks["duration"]),
            }
            interface.apply_playing(engine, self.team_id, store_id, action)


def load_candidate(spec: str, team_id: int, game_map):
    kind, sep, path = spec.partition(":")
    if not sep or not path:
        raise ValueError(f"candidate must be kind:name, got {spec!r}")
    if kind == "rule":
        if path not in STYLES:
            raise ValueError(f"unknown rule candidate {path!r}; available: {', '.join(sorted(STYLES))}")
        from .interface import InterfaceBot
        return InterfaceBot(STYLES[path](team_id))
    if kind == "v5":
        if path not in V5_CACHE:
            state = torch.load(path, map_location="cpu")
            sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
            validate_checkpoint(state, sizes=sizes, game_map=game_map)
            policy = SpiceRushPolicy(sizes)
            policy.load_state_dict(state["policy"])
            V5_CACHE[path] = policy.eval()
        return GreedyV5Bot(team_id, V5_CACHE[path], "cpu")
    if kind in ("expert", "moe"):
        return V6PolicyBot(team_id, kind, path)
    raise ValueError(f"unknown candidate kind {kind!r}; use rule:, v5:, expert:, or moe:")


def load_config() -> dict:
    root = Path(__file__).parent / "configs" / "eval"
    with (root / "seed_sets.yaml").open(encoding="utf-8") as f:
        seeds = yaml.safe_load(f)
    with (root / "held_out_styles.yaml").open(encoding="utf-8") as f:
        held = yaml.safe_load(f)
    return {"seed_sets": seeds, "held_out_styles": held["styles"]}


def resolve_seeds(config: dict, seed_set: str, final: bool) -> list[int]:
    if seed_set not in ("selection", "held_out"):
        raise ValueError(f"unknown seed set {seed_set!r}")
    if seed_set == "held_out" and not final:
        raise ValueError("held-out seeds are reserved for final evaluation; pass --final explicitly")
    entry = config["seed_sets"][seed_set]
    return list(range(int(entry["start"]), int(entry["start"]) + int(entry["count"])))


def lobby_layout(participants: list[str], lobby: str, seed: int, seed_set: str,
                 held_out_styles: list[str], comparison: str, reference: str) -> list[tuple[str, str]]:
    if lobby not in LOBBIES:
        raise ValueError(f"unknown lobby {lobby!r}; choose from {', '.join(LOBBIES)}")
    if not participants:
        raise ValueError("provide at least one participant candidate")
    if len(set(participants)) != len(participants):
        raise ValueError("participant specs must be unique")
    seats: list[tuple[str, str] | None] = [None] * 20
    focus = [comparison] + ([reference] if comparison != reference else [])
    focus_seats = [seat_for(seed % 20), seat_for((seed + 10) % 20)]
    for spec, seat in zip(focus, focus_seats):
        seats[seat] = (spec, "focus")

    if lobby == "champion_heavy":
        rule_pool = ["rule:champion"]
    elif seed_set == "held_out":
        rule_pool = [f"rule:{style}" for style in held_out_styles]
    else:
        rule_pool = [f"rule:{style}" for style in BACKGROUND_STYLES if style not in held_out_styles]
    if not rule_pool:
        raise ValueError("rule-heavy roster is empty after excluding held-out styles")
    candidate_pool = ([p for p in participants if not any(
        p == f"rule:{style}" for style in held_out_styles)]
        if seed_set == "selection" else list(participants))
    if not candidate_pool:
        raise ValueError("expert-heavy roster is empty after excluding held-out styles")

    k = 0
    for seat in range(20):
        if seats[seat] is not None:
            continue
        if lobby == "rule_heavy" or lobby == "champion_heavy":
            candidate = rule_pool[(seed + k) % len(rule_pool)]
        elif lobby == "expert_heavy":
            candidate = candidate_pool[(seed + k) % len(candidate_pool)]
        else:  # mixed: alternate the evaluated population with rule rivals
            pool = candidate_pool if k % 2 else rule_pool
            candidate = pool[(seed + k) % len(pool)]
        seats[seat] = (candidate, "background")
        k += 1
    return [x for x in seats if x is not None]


def play_one(task) -> list[dict]:
    participants, comparison, reference, lobby, seed, seed_set, ticks, held_out_styles, *rest = task
    records = rest[0] if rest else None
    seats = lobby_layout(participants, lobby, seed, seed_set, held_out_styles, comparison, reference)
    # Game owns the calibrated loop; replace its rule placeholders with the selected adapters.
    game = Game(seed, ["rule:strong"] * 20, playing_ticks=ticks, auction_step_ms=500, auction_round_ms=10_000)
    game.specs = [spec for spec, _ in seats]
    game.bots = [load_candidate(spec, team, game.engine.map) for team, (spec, _) in enumerate(seats)]
    game.recorder = game_records.make(records, f"{seed}-{lobby}-{comparison}", game.specs, seed, lobby)
    engine = game.run()
    result = []
    spend = {team: sum(r.winner[1] for r in engine.auction_rounds.values()
                       if r.winner and r.winner[0] == team) for team in engine.teams}
    for item in breakdown(engine):
        spec, role = seats[item["team"]]
        team = engine.teams[item["team"]]
        result.append({"lobby": lobby, "seed_set": seed_set, "seed": seed, "candidate": spec,
                       "comparison_candidate": comparison, "role": role, "seat": item["team"], "rank": item["rank"],
                       "qualified": item["qualified"], "stores": item["stores"],
                       "net_worth": item["net_worth"], "final_cash": item["cash"],
                       "inventory_value": item["inventory_value"],
                       "contract_refund": item["contract_refund"],
                       "auction_spend": spend[item["team"]],
                       "total_revenue": team.total_revenue})
    return result


def summarize(rows: list[dict], participants: list[str], reference: str) -> list[dict]:
    focused: dict[tuple[str, str, str, int], dict] = {}
    for row in rows:
        if row["role"] == "focus":
            focused[(row["lobby"], row["comparison_candidate"], row["candidate"], row["seed"])] = row
    output = []
    for lobby in LOBBIES:
        for participant in participants:
            values = [focused[(lobby, participant, participant, seed)]
                      for seed in sorted({s for lb, comp, actual, s in focused
                                          if lb == lobby and comp == participant and actual == participant})]
            if not values:
                continue
            worth = [float(row["net_worth"]) for row in values]
            if participant == reference:
                diff = [0.0 for _ in values]
            else:
                diff = [float(row["net_worth"]) - float(focused[(lobby, participant, reference, row["seed"])]["net_worth"])
                        for row in values if (lobby, participant, reference, row["seed"]) in focused]
            diff_mean = statistics.fmean(diff) if diff else math.nan
            diff_sd = statistics.stdev(diff) if len(diff) > 1 else 0.0
            half = t_crit(len(diff)) * diff_sd / math.sqrt(len(diff)) if len(diff) > 1 else math.nan
            out = {"lobby": lobby, "candidate": participant, "games": len(values),
                   "mean_net_worth": statistics.fmean(worth),
                   "sd_net_worth": statistics.stdev(worth) if len(worth) > 1 else 0.0,
                   "paired_diff_vs_reference": diff_mean,
                   "paired_ci95_low": diff_mean - half if diff and len(diff) > 1 else "",
                   "paired_ci95_high": diff_mean + half if diff and len(diff) > 1 else "",
                   "qualification_rate": statistics.fmean(bool(r["qualified"]) for r in values),
                   "mean_rank": statistics.fmean(float(r["rank"]) for r in values),
                   "mean_stores": statistics.fmean(float(r["stores"]) for r in values)}
            for field in ("final_cash", "inventory_value", "contract_refund", "auction_spend", "total_revenue"):
                out[f"mean_{field}"] = statistics.fmean(float(r[field]) for r in values)
            output.append(out)
    return output


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"no rows to write to {path}")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def markdown_report(summary: list[dict], participants: list[str], reference: str,
                    seed_set: str, seeds: list[int], elapsed: float) -> str:
    lines = ["# Candidate evaluation", "",
             f"Seed set: `{seed_set}` ({len(seeds)} seeds, {min(seeds)}–{max(seeds)}); "
             f"reference: `{reference}`; 20 teams; 50 ticks; 10 s auction rounds; 500 ms decisions.",
             f"Wall time: {elapsed:.1f} s. Paired 95% intervals compare same-seed net worth to the reference.",
             "Net-worth components reconcile per team: cash + inventory at cheapest supplier + contract refund.", ""]
    columns = ("candidate", "games", "mean_net_worth", "sd_net_worth", "paired_diff_vs_reference",
               "paired_ci95_low", "paired_ci95_high", "qualification_rate", "mean_rank", "mean_stores",
               "mean_final_cash", "mean_inventory_value", "mean_contract_refund")
    for lobby in LOBBIES:
        lines += [f"## {lobby}", "", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
        for row in summary:
            if row["lobby"] == lobby:
                values = [row.get(k, "") for k in columns]
                lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in values) + " |")
        lines.append("")
    lines += ["## Candidates", "", *[f"- `{p}`" for p in participants], ""]
    return "\n".join(lines)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--participants", required=True, help="comma-separated kind:name specs")
    ap.add_argument("--reference", default=None, help="reference participant (defaults to the first)")
    ap.add_argument("--seed-set", choices=("selection", "held_out"), default="selection")
    ap.add_argument("--final", action="store_true", help="authorize access to held-out seeds")
    ap.add_argument("--lobby", default=",".join(LOBBIES))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--ticks", type=int, default=50)
    ap.add_argument("--records", default=None, help="dir for per-game JSON records (off by default)")
    args = ap.parse_args(argv)
    config = load_config()
    try:
        seeds = resolve_seeds(config, args.seed_set, args.final)
        participants = args.participants.split(",")
        if not participants or len(set(participants)) != len(participants):
            raise ValueError("provide one or more unique participant specs")
        reference = args.reference or participants[0]
        if reference not in participants:
            raise ValueError("reference must be one of --participants")
        lobbies = args.lobby.split(",")
        if not lobbies or len(set(lobbies)) != len(lobbies) or not set(lobbies) <= set(LOBBIES):
            raise ValueError(f"--lobby must be a comma list from: {', '.join(LOBBIES)}")
        if args.workers < 1 or args.ticks < 1:
            raise ValueError("--workers and --ticks must be positive")
        # Fail before a long run for invalid specs, missing paths, and bad checkpoint formats.
        for spec in participants:
            kind, _, name = spec.partition(":")
            if kind == "rule" and name not in STYLES:
                raise ValueError(f"unknown rule candidate {spec!r}")
            if kind not in ("rule", "v5", "expert", "moe") or not name:
                raise ValueError(f"invalid candidate spec {spec!r}")
            if kind != "rule" and not Path(name).is_file():
                raise FileNotFoundError(f"checkpoint does not exist: {name}")
    except (ValueError, FileNotFoundError) as exc:
        ap.error(str(exc))

    tasks = [(participants, candidate, reference, lobby, seed, args.seed_set,
              args.ticks, config["held_out_styles"], args.records)
             for candidate in participants for lobby in lobbies for seed in seeds]
    started = time.time()
    if args.workers > 1:
        with Pool(args.workers) as pool:
            games = pool.map(play_one, tasks, chunksize=1)
    else:
        games = [play_one(task) for task in tasks]
    rows = [row for game in games for row in game]
    elapsed = time.time() - started
    summary = summarize(rows, participants, reference)
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "games.csv", rows)
    write_csv(args.out / "summary.csv", summary)
    (args.out / "report.md").write_text(
        markdown_report(summary, participants, reference, args.seed_set, seeds, elapsed), encoding="utf-8")
    (args.out / "run.json").write_text(json.dumps({
        "participants": participants, "reference": reference, "seed_set": args.seed_set,
        "seeds": seeds, "lobbies": lobbies, "ticks": args.ticks,
        "auction_round_ms": 10_000, "auction_step_ms": 500,
        "held_out_styles": config["held_out_styles"], "wall_seconds": elapsed,
    }, indent=2), encoding="utf-8")
    print(f"{len(tasks)} games, {len(rows)} team rows in {elapsed:.1f}s -> {args.out}")


if __name__ == "__main__":
    main()
