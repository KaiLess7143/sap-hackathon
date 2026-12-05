"""Opponent pool for self-play (PLAN.md §5): a mix of varied heuristic bots
(competent from the start, not random), older snapshots of the policy being
trained, and a thin slice of a random-but-valid baseline. Sampled fresh for
every episode so the learner keeps seeing variety instead of one fixed foe.
"""
from __future__ import annotations

import copy
import random
from typing import Optional

import torch

from .env import CONTRACT_NONE, MARKUP_BUCKETS, QTY_BUCKETS, apply_playing_action
from .policy import PLAYING_HEADS, SpiceRushPolicy
from .simulator.engine import Engine
from .simulator.heuristic_bot import VARIED_CONFIGS, HeuristicBot
from .simulator.strong_bot import StrongBot
from .simulator.rival_styles import AdaptiveBot, MultiSupplier, STYLES


class RandomOpponent:
    """Acts randomly but only within valid moves — a weak baseline kept at
    low weight in the pool so the learner doesn't forget how to punish it."""

    def __init__(self, rng: Optional[random.Random] = None):
        self.rng = rng or random.Random()

    def decide_bid(self, engine: Engine, store_id: int) -> Optional[int]:
        if self.rng.random() < 0.5:
            return None
        team = engine.teams[self._team_id(engine)]
        if team.balance < 1:
            return None
        return self.rng.randint(1, team.balance)

    def act_playing(self, engine: Engine) -> None:
        team_id = self._team_id(engine)
        team = engine.teams[team_id]
        for store_id in team.owned_stores:
            action = {
                "price_bucket": self.rng.randrange(len(QTY_BUCKETS) + 2),
                "contract_action": self.rng.choice([CONTRACT_NONE, 1, 1]),
                "supplier": self.rng.randrange(len(engine.map.suppliers)),
                "qty_bucket": self.rng.randrange(len(QTY_BUCKETS)),
                "markup_bucket": self.rng.randrange(len(MARKUP_BUCKETS)),
                "duration_bucket": self.rng.randrange(3),
            }
            action["price_bucket"] = min(action["price_bucket"], 5)
            apply_playing_action(engine, team_id, store_id, action)

    def _team_id(self, engine: Engine) -> int:
        # Assigned by League when constructing the opponent list for an
        # episode; set externally right after instantiation (see sample()).
        return self.team_id  # type: ignore[attr-defined]


class PolicySnapshotOpponent:
    """Plays using a frozen copy of a past version of the policy being
    trained — the self-play half of the league."""

    def __init__(self, policy: SpiceRushPolicy, device: str = "cpu"):
        self.policy = policy
        self.device = device
        self.team_id = 0  # set externally per episode

    @torch.no_grad()
    def decide_auction(self, engine):
        from .env import bid_from_auction_action, encode_observation
        from .policy import sample_action
        obs = torch.tensor([encode_observation(engine, self.team_id)], dtype=torch.float32, device=self.device)
        action, _ = sample_action(self.policy(obs), "AUCTION")
        sid = action["auction_store"]
        return sid, bid_from_auction_action(engine, self.team_id, action["participate"], action["bid_bucket"], sid)

    @torch.no_grad()
    def decide_bid(self, engine: Engine, store_id: int) -> Optional[int]:
        from .env import bid_from_auction_action, encode_observation

        obs = torch.tensor([encode_observation(engine, self.team_id)], dtype=torch.float32, device=self.device)
        out = self.policy(obs)
        logits_participate = out.logits["participate"][0]
        logits_bid = out.logits["bid_bucket"][0]
        participate = int(torch.distributions.Categorical(logits=logits_participate).sample().item())
        bid_bucket = int(torch.distributions.Categorical(logits=logits_bid).sample().item())
        return bid_from_auction_action(engine, self.team_id, participate, bid_bucket, store_id)

    @torch.no_grad()
    def act_playing(self, engine: Engine) -> None:
        from .env import encode_observation
        from .policy import MAX_STORE_SLOTS

        team = engine.teams[self.team_id]
        slots = sorted(team.owned_stores)
        if not slots:
            return
        obs = torch.tensor([encode_observation(engine, self.team_id)], dtype=torch.float32, device=self.device)
        out = self.policy(obs)
        for slot_idx, store_id in enumerate(slots[:MAX_STORE_SLOTS]):
            sub_action = {}
            for name in PLAYING_HEADS:
                logits = out.logits[name][0, slot_idx]
                sub_action[name] = int(torch.distributions.Categorical(logits=logits).sample().item())
            apply_playing_action(engine, self.team_id, store_id, sub_action)


class League:
    def __init__(self, heuristic_weight: float = 0.5, self_play_weight: float = 0.4,
                 random_weight: float = 0.1, max_snapshots: int | None = 20, device: str = "cpu",
                 strong_weight: float = 0.0, adaptive_weight: float = 0.0,
                 multi_supplier_weight: float = 0.0, dynamic_economist_weight: float = 0.0,
                 fast_adaptive_weight: float = 0.0, conservative_weight: float = 0.0,
                 zone_portfolio_weight: float = 0.0):
        total = (heuristic_weight + self_play_weight + random_weight + strong_weight
                 + adaptive_weight + multi_supplier_weight + dynamic_economist_weight
                 + fast_adaptive_weight + conservative_weight + zone_portfolio_weight)
        if total <= 0:
            raise ValueError("Opponent league needs a positive total weight")
        self.heuristic_weight = heuristic_weight / total
        self.self_play_weight = self_play_weight / total
        self.random_weight = random_weight / total
        self.strong_weight = strong_weight / total
        self.adaptive_weight = adaptive_weight / total
        self.multi_supplier_weight = multi_supplier_weight / total
        self.dynamic_economist_weight = dynamic_economist_weight / total
        self.fast_adaptive_weight = fast_adaptive_weight / total
        self.conservative_weight = conservative_weight / total
        self.zone_portfolio_weight = zone_portfolio_weight / total
        self.max_snapshots = max_snapshots
        self.device = device
        self.snapshots: list[dict] = []  # list of state_dicts

    def add_snapshot(self, policy: SpiceRushPolicy) -> None:
        self.snapshots.append(copy.deepcopy(policy.state_dict()))
        if self.max_snapshots is not None and len(self.snapshots) > self.max_snapshots:
            self.snapshots.pop(0)

    def sample_opponents(self, n: int, rng: Optional[random.Random] = None,
                          current_policy: Optional[SpiceRushPolicy] = None):
        rng = rng or random.Random()
        opponents = []
        for team_id in range(1, n + 1):
            kind = rng.random()
            if kind < self.heuristic_weight or not self.snapshots:
                cfg = rng.choice(VARIED_CONFIGS)
                opp = HeuristicBot(team_id, cfg)
            elif kind < self.heuristic_weight + self.self_play_weight:
                policy = SpiceRushPolicy(current_policy.sizes if current_policy is not None else None)
                policy.load_state_dict(rng.choice(self.snapshots))
                policy.to(self.device)
                policy.eval()
                opp = PolicySnapshotOpponent(policy, device=self.device)
                opp.team_id = team_id
            elif kind < self.heuristic_weight + self.self_play_weight + self.random_weight:
                opp = RandomOpponent(rng)
                opp.team_id = team_id
            elif kind < (1 - self.adaptive_weight - self.multi_supplier_weight
                         - self.dynamic_economist_weight - self.fast_adaptive_weight
                         - self.conservative_weight - self.zone_portfolio_weight):
                opp = StrongBot(team_id)
            elif kind < (1 - self.multi_supplier_weight - self.dynamic_economist_weight
                         - self.fast_adaptive_weight - self.conservative_weight
                         - self.zone_portfolio_weight):
                opp = AdaptiveBot(team_id)
            elif kind < (1 - self.dynamic_economist_weight - self.fast_adaptive_weight
                         - self.conservative_weight - self.zone_portfolio_weight):
                opp = MultiSupplier(team_id)
            elif kind < 1 - self.fast_adaptive_weight - self.conservative_weight - self.zone_portfolio_weight:
                opp = STYLES["dynamic_economist"](team_id)
            elif kind < 1 - self.conservative_weight - self.zone_portfolio_weight:
                opp = STYLES["fast_adaptive"](team_id)
            elif kind < 1 - self.zone_portfolio_weight:
                opp = STYLES["conservative_investor"](team_id)
            else:
                opp = STYLES["zone_portfolio"](team_id)
            opponents.append(opp)
        return opponents
