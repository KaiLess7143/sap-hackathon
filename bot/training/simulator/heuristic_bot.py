"""Python port of SpiceRush/playbot's NaiveStrategy (same bid-multiplier /
price-margin knobs already used as rivals in scripts/run-match.sh), adapted
to call the local Engine directly instead of the real HTTP API. Used as the
"competent, varied, not-random" opponents in the self-play league (see
PLAN.md §5) and can also stand in as a smoke-test baseline for the engine.
"""
from __future__ import annotations

from dataclasses import dataclass

from .engine import Engine


@dataclass
class HeuristicConfig:
    bid_multiplier: float = 0.3
    price_margin: float = 1.2
    contract_qty: int = 10
    contract_dur: int = 20
    max_contracts: int = 3


class HeuristicBot:
    """One instance per team per game — holds the small bit of per-team
    memory the original Go bot keeps (already-priced stores, bid rounds)."""

    def __init__(self, team_id: int, cfg: HeuristicConfig | None = None):
        self.team_id = team_id
        self.cfg = cfg or HeuristicConfig()
        self._bid_rounds: set[int] = set()
        self._priced_stores: set[int] = set()

    def decide_bid(self, engine: Engine, store_id: int) -> int | None:
        """Mirrors handleSingleAuction: sit out if already own a store, bid a
        fixed fraction of balance but always above the current high bid."""
        team = engine.teams[self.team_id]
        if len(team.owned_stores) > 0:
            return None
        amount = int(team.balance * self.cfg.bid_multiplier)
        remaining = sum(owner == -1 for owner in engine.store_owner)
        unqualified = sum(not contender.owned_stores for contender in engine.teams.values())
        if len(engine.teams) >= 10 and remaining <= unqualified + 4:
            amount = max(amount, min(70_000, team.balance - 10_000))
        if amount < 1:
            amount = 1
        auction = engine.round_for_store(store_id)
        if auction is None or (auction.high_bid and auction.high_bid.team_id == self.team_id):
            return None
        if auction.high_bid and amount <= auction.high_bid.amount:
            return None
        return min(amount, team.balance, engine.rules.auction_max_bid)

    def act_playing(self, engine: Engine) -> None:
        """Mirrors handleContracts + handlePricing, called once per tick."""
        team = engine.teams[self.team_id]
        if not team.owned_stores:
            return
        store_id = next(iter(team.owned_stores))

        active_count = sum(1 for c in team.contracts.values() if c.status in ("ACTIVE", "QUEUED"))
        covered_suppliers = {
            c.supplier_id for c in team.contracts.values() if c.status in ("ACTIVE", "QUEUED")
        }
        if active_count < self.cfg.max_contracts:
            for supplier in engine.map.suppliers:
                if active_count >= self.cfg.max_contracts:
                    break
                if supplier.id in covered_suppliers:
                    continue
                contract_id = engine.sign_contract(
                    self.team_id, store_id, supplier.id,
                    min(self.cfg.contract_qty, supplier.capacity_per_tick), supplier.price_per_unit,
                    min(self.cfg.contract_dur, engine.max_duration_ticks()),
                )
                if contract_id is not None:
                    covered_suppliers.add(supplier.id)
                    active_count += 1
                    if store_id not in self._priced_stores:
                        price = max(1, int(supplier.price_per_unit * self.cfg.price_margin))
                        engine.set_price(self.team_id, store_id, price)
                        self._priced_stores.add(store_id)


# The varied rival roster already used in scripts/run-match.sh — a sensible,
# non-random, non-RL-specific starting point for the self-play league's
# "heuristic" slice (PLAN.md §5.1).
VARIED_CONFIGS = [
    HeuristicConfig(bid_multiplier=0.2, price_margin=1.1),
    HeuristicConfig(bid_multiplier=0.3, price_margin=1.2),
    HeuristicConfig(bid_multiplier=0.4, price_margin=1.3),
    HeuristicConfig(bid_multiplier=0.5, price_margin=1.4),
    HeuristicConfig(bid_multiplier=0.25, price_margin=1.15),
    HeuristicConfig(bid_multiplier=0.35, price_margin=1.25),
    HeuristicConfig(bid_multiplier=0.45, price_margin=1.35),
]
