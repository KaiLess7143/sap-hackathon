"""Deterministic two-store baseline for held-out simulator evaluations.

The parameters are deliberately simple and remain independent of PPO.
They are a candidate strategy from the earlier parameter sweep, updated for
the calibrated incremental auction and contract timing.
"""
from __future__ import annotations

from .engine import Engine


class StrongBot:
    def __init__(self, team_id: int, max_bid: int = 30_000, price: int = 45,
                 quantity: int = 225):
        self.team_id = team_id
        self.max_bid = max_bid
        self.price = price
        self.quantity = quantity

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        owned = engine.teams[self.team_id].owned_stores
        candidates = sorted(engine.open_rounds, key=lambda a: (
            sum(engine.map.zones[z].population for z in engine.map.stores[a.store_id].zone_ids),
            len(engine.map.stores[a.store_id].zone_ids),
        ), reverse=True)
        if not candidates:
            return 0, None
        for auction in candidates:
            sid = auction.store_id
            if len(owned) >= engine.max_stores_per_team:
                break
            if len(engine.map.stores[sid].zone_ids) < 2:
                continue
            if auction.high_bid and auction.high_bid.team_id == self.team_id:
                continue
            minimum = max(engine.rules.auction_min_bid,
                          auction.high_bid.amount + 1 if auction.high_bid else 1)
            if minimum <= min(self.max_bid, engine.teams[self.team_id].balance,
                              engine.rules.auction_max_bid):
                return sid, max(1_000, minimum)
        return candidates[0].store_id, None

    def act_playing(self, engine: Engine) -> None:
        team = engine.teams[self.team_id]
        duration = engine.max_duration_ticks()
        suppliers = sorted(engine.map.suppliers, key=lambda s: (s.price_per_unit, s.id))
        for slot, sid in enumerate(sorted(team.owned_stores)):
            engine.set_price(self.team_id, sid, self.price)
            if duration < 2 or engine.tick >= engine.playing_ticks - 2:
                continue
            live = [c for c in team.contracts.values()
                    if c.store_id == sid and c.status in ("QUEUED", "ACTIVE")]
            if any(c.status == "QUEUED" or c.end_tick > engine.tick + 1 for c in live):
                continue
            supplier = suppliers[slot % len(suppliers)]
            qty = min(self.quantity, engine.map.stores[sid].shelf_capacity,
                      supplier.capacity_per_tick)
            engine.sign_contract(self.team_id, sid, supplier.id, qty,
                                 supplier.price_per_unit, duration)
