"""Effective rules from the pinned upstream GameProperties and SecurityProperties.

Override these with the organizer's settings, not guesses about the game length.
Only transport (HTTP/SSE, authentication, network latency) is outside this model.
"""
from dataclasses import dataclass, fields
import math

REFERENCE_REPOSITORY = "https://github.com/lmarsanu/SpiceRush"
REFERENCE_REVISION = "1144c9b17402ff915b6285eb0aecfedd45bafaf0"
SIMULATOR_VERSION = 2


def java_round(value: float) -> int:
    """Math.round for the finite, nonnegative demand values used by the server."""
    return math.floor(value + 0.5)


@dataclass(frozen=True)
class GameRules:
    demand_per_customer: float = 1.5
    demand_elasticity_k: float = 3.0
    fulfillment_target: float = 0.8
    fulfillment_reward_scale: float = 0.02
    stockout_penalty_scale: float = 0.05
    rating_delta_scale: float = 0.05
    min_rating: float = 0.5
    max_rating: float = 5.0
    initial_rating: float = 3.0
    contract_cancel_penalty_percent: int = 20
    max_contract_duration_fraction: float = 0.1
    max_contracts_per_team: int = 5000
    max_live_contracts_per_team: int = 256
    auction_strategy: str = "SEQUENTIAL"
    auction_round_duration_ms: int = 10000
    auction_poll_interval_ms: int = 250
    auction_bid_cooldown_ms: int = 500
    auction_max_stores_per_team: int = 2
    auction_min_bid: int = 1
    auction_max_bid: int = 1000000
    public_store_visibility: bool = False
    expose_queued_demand: bool = False

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(value, (int, float)) and not math.isfinite(value):
                raise ValueError(f"{field.name} must be finite")
            if field.type is int and (type(value) is not int or value < 0):
                raise ValueError(f"{field.name} must be a nonnegative integer")
        if self.auction_strategy not in ("SEQUENTIAL", "ZONE_PARALLEL"):
            raise ValueError("auction_strategy must be SEQUENTIAL or ZONE_PARALLEL")
        if not 0 < self.min_rating <= self.initial_rating <= self.max_rating:
            raise ValueError("invalid rating range")
        if not 0 < self.max_contract_duration_fraction <= 1:
            raise ValueError("max_contract_duration_fraction must be in (0, 1]")
        if not 0 <= self.contract_cancel_penalty_percent <= 100 or not 0 <= self.fulfillment_target <= 1:
            raise ValueError("invalid penalty or fulfillment target")
        if self.demand_elasticity_k <= 0 or min(self.demand_per_customer, self.fulfillment_reward_scale,
                                               self.stockout_penalty_scale, self.rating_delta_scale) < 0:
            raise ValueError("invalid demand or rating scale")
        if min(self.auction_round_duration_ms, self.auction_poll_interval_ms, self.auction_bid_cooldown_ms,
               self.auction_max_stores_per_team, self.auction_min_bid,
               self.max_contracts_per_team, self.max_live_contracts_per_team) <= 0:
            raise ValueError("timings, budgets and minimum bid must be positive")
        if self.auction_max_bid < self.auction_min_bid:
            raise ValueError("auction_max_bid must be >= auction_min_bid")
