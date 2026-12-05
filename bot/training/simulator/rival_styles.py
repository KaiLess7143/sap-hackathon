"""Distinct legal rule opponents for stress tests and held-out tournaments.

These are deliberately separate from the training expert. A holdout result
means more when the opponent does not follow the expert's own rules.
"""
from __future__ import annotations

from .engine import Engine
from .strong_bot import StrongBot


class HighBidder(StrongBot):
    """Pays heavily for the best overlapping stores, retaining supply cash."""

    def __init__(self, team_id: int):
        super().__init__(team_id, max_bid=70_000)

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        sid, minimum_bid = super().decide_auction(engine)
        if minimum_bid is None:
            return sid, None
        ceiling = min(self.max_bid, engine.rules.auction_max_bid,
                      engine.teams[self.team_id].balance - 20_000)
        if ceiling < minimum_bid:
            return sid, None
        return sid, max(minimum_bid, min(60_000, ceiling))


class PriceCutter(StrongBot):
    """Uses a low shelf price to compete for demand and rating."""

    def __init__(self, team_id: int):
        super().__init__(team_id, price=28)


class AdaptiveBot(StrongBot):
    """Crowded-lobby baseline with a one-zone fallback and tunable economics."""

    def __init__(self, team_id: int, price: int = 44, quantity: int = 100,
                 multi_bid_cap: int = 30_000, single_bid_cap: int = 2_000):
        super().__init__(team_id, max_bid=multi_bid_cap, price=price,
                         quantity=quantity)
        self.single_bid_cap = single_bid_cap

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        team = engine.teams[self.team_id]
        candidates = sorted(engine.open_rounds, key=lambda a: (
            sum(engine.map.zones[z].population for z in engine.map.stores[a.store_id].zone_ids),
            len(engine.map.stores[a.store_id].zone_ids)), reverse=True)
        if not candidates:
            return 0, None
        remaining_multi = sum(engine.store_owner[s.id] == -1 and len(s.zone_ids) >= 2
                              for s in engine.map.stores)
        allow_single = remaining_multi < max(2, len(engine.teams) // 3)
        if len(team.owned_stores) >= engine.max_stores_per_team:
            return candidates[0].store_id, None
        remaining = sum(owner == -1 for owner in engine.store_owner)
        unqualified = sum(not contender.owned_stores for contender in engine.teams.values())
        if team.owned_stores and remaining <= unqualified + 2:
            return candidates[0].store_id, None
        for auction in candidates:
            store = engine.map.stores[auction.store_id]
            if len(store.zone_ids) < 2 and not allow_single:
                continue
            if auction.high_bid and auction.high_bid.team_id == self.team_id:
                continue
            minimum = max(engine.rules.auction_min_bid,
                          auction.high_bid.amount + 1 if auction.high_bid else 1)
            cap = self.max_bid if len(store.zone_ids) >= 2 else self.single_bid_cap
            urgent = not team.owned_stores and (remaining_multi <= 4 or
                                                (len(engine.teams) >= 10 and
                                                 remaining <= unqualified + 4))
            if urgent:
                # Qualification is worth more than a cheap auction win. On
                # the final fallback shops, bid competitively or miss PLAYING.
                cap = max(cap, 70_000)
            available = min(cap, engine.rules.auction_max_bid,
                            team.balance - int(engine.starting_balance * 0.20))
            if minimum <= available:
                return auction.store_id, min(available, max(40_000 if urgent else 1_000, minimum))
        return candidates[0].store_id, None


class SupplierHoarder(StrongBot):
    """Offers a premium on cheap capacity and orders close to its limit."""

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
            offered = supplier.price_per_unit + 4
            qty = min(supplier.capacity_per_tick, team.balance // (offered * duration))
            if qty > 0:
                engine.sign_contract(self.team_id, sid, supplier.id, qty,
                                     offered, duration)


class MultiSupplier(AdaptiveBot):
    """Spreads smaller deliveries over three suppliers per owned store."""

    def act_playing(self, engine: Engine) -> None:
        team = engine.teams[self.team_id]
        duration = engine.max_duration_ticks()
        suppliers = sorted(engine.map.suppliers, key=lambda s: (s.price_per_unit, s.id))[:3]
        for sid in sorted(team.owned_stores):
            engine.set_price(self.team_id, sid, self.price)
            if duration < 2 or engine.tick >= engine.playing_ticks - 2:
                continue
            for supplier in suppliers:
                live = [c for c in team.contracts.values()
                        if c.store_id == sid and c.supplier_id == supplier.id
                        and c.status in ("QUEUED", "ACTIVE")]
                if any(c.status == "QUEUED" or c.end_tick > engine.tick + 1 for c in live):
                    continue
                qty = min(35, supplier.capacity_per_tick,
                          team.balance // (supplier.price_per_unit * duration))
                if qty > 0:
                    engine.sign_contract(self.team_id, sid, supplier.id, qty,
                                         supplier.price_per_unit, duration)


class StyleSwitcher(StrongBot):
    """Starts with low prices, then shifts to margin once ratings settle."""

    def act_playing(self, engine: Engine) -> None:
        self.price = 28 if engine.tick < engine.playing_ticks // 2 else 45
        super().act_playing(engine)


class SloppyBidder(HighBidder):
    """Spends too much at auction and delays pricing for the first ticks."""

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        sid, minimum_bid = StrongBot.decide_auction(self, engine)
        if minimum_bid is None:
            return sid, None
        ceiling = min(engine.rules.auction_max_bid,
                      engine.teams[self.team_id].balance - 40_000)
        if ceiling < minimum_bid:
            return sid, None
        return sid, max(minimum_bid, min(45_000, ceiling))

    def act_playing(self, engine: Engine) -> None:
        if engine.tick < 3:
            return
        super().act_playing(engine)


STYLES = {
    "strong": StrongBot,
    "adaptive": AdaptiveBot,
    "high_bidder": HighBidder,
    "price_cutter": PriceCutter,
    "supplier_hoarder": SupplierHoarder,
    "multi_supplier": MultiSupplier,
    "style_switcher": StyleSwitcher,
    "sloppy": SloppyBidder,
}
