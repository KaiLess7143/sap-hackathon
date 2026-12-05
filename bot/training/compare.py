"""Paired-seed policy versus a strong fixed strategy on the calibrated simulator."""
from __future__ import annotations

import argparse
import random
import statistics

import torch

from .checkpoint import validate_checkpoint
from .env import ActionSpaceSizes, MAX_RIVALS, apply_playing_action, bid_from_auction_action, encode_observation
from .expert import expert_action
from .policy import SpiceRushPolicy, sample_action
from .simulator.engine import AUCTION, PLAYING, Engine
from .simulator.heuristic_bot import HeuristicBot, VARIED_CONFIGS
from .simulator.map_loader import load_map
from .simulator.rules import GameRules
from .simulator.strong_bot import StrongBot
from .simulator.rival_styles import STYLES

DEFAULT_RIVAL_STYLES = ["strong", "strong", "high_bidder", "price_cutter",
                        "supplier_hoarder", "multi_supplier", "style_switcher",
                        "sloppy", "heuristic"]
NO_STORE_SCORE_PENALTY = 300_000


def competitive_score(net_worth: float, qualified: bool) -> float:
    """Tournament score; a team without a shop cannot qualify as a finalist."""
    return net_worth if qualified else net_worth - NO_STORE_SCORE_PENALTY


class PolicyBot:
    def __init__(self, team_id: int, policy: SpiceRushPolicy, device: str):
        self.team_id, self.policy, self.device = team_id, policy, device

    @torch.no_grad()
    def _act(self, engine: Engine, phase: str) -> dict:
        obs = torch.tensor([encode_observation(engine, self.team_id)], dtype=torch.float32,
                           device=self.device)
        return sample_action(self.policy(obs), phase)[0]

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        a = self._act(engine, AUCTION)
        sid = a["auction_store"]
        return sid, bid_from_auction_action(engine, self.team_id, a["participate"], a["bid_bucket"], sid)

    def act_playing(self, engine: Engine) -> None:
        a = self._act(engine, PLAYING)
        for sid, sub in zip(sorted(engine.teams[self.team_id].owned_stores), a["playing"]):
            apply_playing_action(engine, self.team_id, sid, sub)


class ExpertBot:
    def __init__(self, team_id: int = 0):
        self.team_id = team_id

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        a = expert_action(engine, self.team_id)
        sid = a["auction_store"]
        return sid, bid_from_auction_action(engine, self.team_id, a["participate"], a["bid_bucket"], sid)

    def act_playing(self, engine: Engine) -> None:
        a = expert_action(engine, self.team_id)
        for sid, sub in zip(sorted(engine.teams[self.team_id].owned_stores), a["playing"]):
            apply_playing_action(engine, self.team_id, sid, sub)


def run_episode(game_map, game_cfg: dict, seed: int, rival_configs: list,
                learner, strong_rivals: int = 0,
                rival_styles: list[str] | None = None,
                learner_seat: int = 0,
                details: dict | None = None) -> tuple[float, int, bool]:
    if len(rival_configs) < 19:
        raise ValueError("strategic simulations require at least twenty player teams")
    rng = random.Random(seed)
    team_ids = list(range(len(rival_configs) + 1))
    if learner_seat not in team_ids:
        raise ValueError("learner_seat must be a team ID in the game")
    opponent_ids = [team_id for team_id in team_ids if team_id != learner_seat]
    learner.team_id = learner_seat
    opponents = [(HeuristicBot(team_id, cfg) if rival_styles and rival_styles[i] == "heuristic" else
                  STYLES[rival_styles[i]](team_id) if rival_styles else
                  StrongBot(team_id) if i < strong_rivals else HeuristicBot(team_id, cfg))
                 for i, (team_id, cfg) in enumerate(zip(opponent_ids, rival_configs))]
    engine = Engine(game_map, team_ids,
                    starting_balance=game_cfg["starting_balance"],
                    playing_ticks=game_cfg["playing_ticks"], rng=rng,
                    rules=GameRules(**game_cfg.get("rules", {})))
    controllers = [learner] + opponents
    while engine.phase == AUCTION:
        requests = []
        for controller in controllers:
            if hasattr(controller, "decide_auction"):
                sid, amount = controller.decide_auction(engine)
            else:
                auction = rng.choice(engine.open_rounds)
                sid = auction.store_id
                amount = controller.decide_bid(engine, sid)
            auction = engine.round_for_store(sid)
            if auction:
                requests.append((controller.team_id, auction.id, amount))
        rng.shuffle(requests)
        for team_id, auction_id, amount in requests:
            if amount is not None:
                engine.submit_bid(team_id, auction_id, amount)
        engine.advance_auction(game_cfg.get("auction_decision_ms", 500))
    while engine.phase == PLAYING:
        order = controllers[:]
        rng.shuffle(order)
        for controller in order:
            controller.act_playing(engine)
        engine.step_tick()
    worth = engine.net_worth(learner_seat)
    qualified = engine.classification(learner_seat) is None
    rank = 1 + sum((engine.classification(t) is None, engine.net_worth(t)) >=
                   (qualified, worth) for t in engine.teams if t != learner_seat)
    if details is not None:
        details["learner_classification"] = engine.classification(learner_seat)
        details["competitive_score"] = competitive_score(worth, qualified)
        details["rival_dnq"] = sum(engine.classification(t) in ("DNQ", "DNS")
                                    for t in opponent_ids)
        details["rival_dsq"] = sum(engine.classification(t) == "DSQ" for t in opponent_ids)
        details["rival_competitive_scores"] = [competitive_score(
            engine.net_worth(t), engine.classification(t) is None) for t in opponent_ids]
    return worth, rank, qualified


def paired_difference(primary: list[tuple], reference: list[tuple]) -> tuple[float, float, int]:
    """Mean qualification-adjusted difference, SE, and wins on matched seeds."""
    differences = [competitive_score(a[0], a[2]) - competitive_score(b[0], b[2])
                   for a, b in zip(primary, reference, strict=True)]
    mean = statistics.mean(differences)
    se = statistics.stdev(differences) / len(differences) ** 0.5 if len(differences) > 1 else 0.0
    return mean, se, sum(delta > 0 for delta in differences)


def main() -> None:
    torch.set_num_threads(1)
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--reference-checkpoint", help="Second V5 policy to compare on matched seeds and seats")
    parser.add_argument("--episodes", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--policy-only", action="store_true")
    parser.add_argument("--num-opponents", type=int, default=19)
    parser.add_argument("--strong-rivals", type=int, default=None)
    parser.add_argument("--rivals", help="Comma-separated named rival styles, e.g. high_bidder,price_cutter,supplier_hoarder")
    parser.add_argument("--candidates", default="RL,discrete_expert,strong_direct",
                        help="Comma-separated learner candidates; names include RL, discrete_expert and rival styles")
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    state = torch.load(args.checkpoint, map_location=device)
    validate_checkpoint(state)
    game_cfg = state["config"]["game"]
    game_map = load_map(game_cfg.get("map_path"))
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    validate_checkpoint(state, sizes=sizes, game_map=game_map)
    policy = SpiceRushPolicy(sizes).to(device)
    policy.load_state_dict(state["policy"])
    policy.eval()
    reference_policy = None
    if args.reference_checkpoint:
        reference_state = torch.load(args.reference_checkpoint, map_location=device)
        validate_checkpoint(reference_state, sizes=sizes, game_map=game_map)
        if reference_state["config"]["game"] != game_cfg:
            parser.error("reference checkpoint game settings differ from primary checkpoint")
        reference_policy = SpiceRushPolicy(sizes).to(device)
        reference_policy.load_state_dict(reference_state["policy"])
        reference_policy.eval()
    if args.num_opponents < 19:
        parser.error("evaluations require at least 19 opponents (20 players total)")
    if args.num_opponents > MAX_RIVALS:
        parser.error(f"observation supports at most {MAX_RIVALS} opponents")
    if args.strong_rivals is not None and not 0 <= args.strong_rivals <= args.num_opponents:
        parser.error("--strong-rivals must be between 0 and --num-opponents")
    if args.rivals and args.strong_rivals is not None:
        parser.error("use --rivals or --strong-rivals, not both")
    rival_styles = (args.rivals.split(",") if args.rivals else
                    None if args.strong_rivals is not None else
                    [DEFAULT_RIVAL_STYLES[i % len(DEFAULT_RIVAL_STYLES)]
                     for i in range(args.num_opponents)])
    if rival_styles and (len(rival_styles) != args.num_opponents or
                         any(name not in STYLES and name != "heuristic" for name in rival_styles)):
        parser.error("--rivals needs one name per opponent from: heuristic, " + ", ".join(STYLES))
    candidate_names = ["RL"] if args.policy_only else args.candidates.split(",")
    candidates = {"RL": lambda: PolicyBot(0, policy, device),
                  "discrete_expert": lambda: ExpertBot(0),
                  "strong_direct": lambda: StrongBot(0),
                  "heuristic": lambda: HeuristicBot(0)}
    candidates.update({name: (lambda style=style: style(0)) for name, style in STYLES.items()})
    if reference_policy is not None:
        candidates["RL_ref"] = lambda: PolicyBot(0, reference_policy, device)
    if any(name not in candidates for name in candidate_names):
        parser.error("unknown candidate; choose from " + ", ".join(candidates))
    all_results = {}
    for label in candidate_names:
        factory = candidates[label]
        results, details_per_episode = [], []
        for ep in range(args.episodes):
            opponent_rng = random.Random(args.seed + ep)
            configs = [opponent_rng.choice(VARIED_CONFIGS) for _ in range(args.num_opponents)]
            torch.manual_seed(args.seed + ep)
            details = {}
            results.append(run_episode(game_map, game_cfg, args.seed + ep, configs,
                                       factory(), args.strong_rivals or 0, rival_styles,
                                       learner_seat=ep % (args.num_opponents + 1), details=details))
            details_per_episode.append(details)
        all_results[label] = results
        mean_worth = sum(r[0] for r in results) / len(results)
        std_worth = statistics.pstdev(r[0] for r in results)
        mean_rank = sum(r[1] for r in results) / len(results)
        qualified = sum(r[2] for r in results)
        rival_dnq = [d["rival_dnq"] for d in details_per_episode]
        adjusted = [d["competitive_score"] for d in details_per_episode]
        print(f"{label}: mean net worth {mean_worth:.1f}, std {std_worth:.1f}, "
              f"adjusted score {statistics.mean(adjusted):.1f}, "
              f"mean rank {mean_rank:.2f}/{args.num_opponents + 1}, "
              f"qualified {qualified}/{len(results)}, "
              f"rival DNQ mean {statistics.mean(rival_dnq):.2f}/{args.num_opponents} "
              f"range {min(rival_dnq)}..{max(rival_dnq)}, "
              f"finalist eligible {qualified == len(results)}")
    if len(candidate_names) > 1:
        primary = candidate_names[0]
        for reference in candidate_names[1:]:
            mean, se, wins = paired_difference(all_results[primary], all_results[reference])
            print(f"paired {primary} - {reference}: mean adjusted score difference {mean:.1f} "
                  f"+/- SE {se:.1f}, wins {wins}/{args.episodes}")


if __name__ == "__main__":
    main()
