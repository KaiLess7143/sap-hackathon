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


def _store_profit_estimate(engine: Engine, team_id: int, store_id: int) -> float:
    """Estimate incremental operating profit using only map/public market data."""
    store = engine.map.stores[store_id]
    supplier_cost = min(s.price_per_unit for s in engine.map.suppliers)
    average_cost = sum(s.price_per_unit for s in engine.map.suppliers) / len(engine.map.suppliers)
    reservation = average_cost * engine.rules.demand_elasticity_k
    target_price = (reservation + average_cost) / 2
    expected_units = 0.0
    for zone_id in store.zone_ids:
        zone = engine.map.zones[zone_id]
        existing_rating = sum(engine.store_rating[sid] for sid in zone.store_ids
                              if engine.store_owner[sid] not in (-1, team_id))
        own_rating = sum(engine.store_rating[sid] for sid in zone.store_ids
                         if engine.store_owner[sid] == team_id)
        share = engine.rules.initial_rating / max(
            engine.rules.initial_rating, existing_rating + own_rating + engine.rules.initial_rating)
        customers = zone.population * share
        willing_fraction = max(0.0, 1.0 - target_price / reservation)
        expected_units += customers * engine.rules.demand_per_customer * willing_fraction
    expected_units = min(expected_units, store.shelf_capacity,
                         sum(s.capacity_per_tick for s in engine.map.suppliers))
    per_tick_margin = max(0.0, target_price - supplier_cost) * expected_units
    remaining_ticks = max(0, engine.playing_ticks - engine.tick)
    return per_tick_margin * remaining_ticks


class DynamicEconomist(StrongBot):
    """Values stores by incremental demand, shelf capacity, and operating margin."""

    bid_fraction = 0.46
    reserve_fraction = 0.24
    urgent_fraction = 0.55

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        team = engine.teams[self.team_id]
        candidates = [a for a in engine.open_rounds
                      if not (a.high_bid and a.high_bid.team_id == self.team_id)]
        if not candidates or len(team.owned_stores) >= engine.max_stores_per_team:
            return (candidates[0].store_id if candidates else 0), None
        unowned = sum(owner == -1 for owner in engine.store_owner)
        unqualified = sum(not t.owned_stores for t in engine.teams.values())
        urgent = not team.owned_stores and unowned <= unqualified + 4
        scored = sorted(((
            _store_profit_estimate(engine, self.team_id, a.store_id), a
        ) for a in candidates), key=lambda x: (x[0], len(engine.map.stores[x[1].store_id].zone_ids)), reverse=True)
        reserve = int(engine.starting_balance * self.reserve_fraction)
        available = min(engine.rules.auction_max_bid, team.balance - reserve)
        for value, auction in scored:
            minimum = max(engine.rules.auction_min_bid,
                          auction.high_bid.amount + 1 if auction.high_bid else 1)
            cap = int(value * self.bid_fraction)
            if urgent:
                cap = max(cap, int(engine.starting_balance * self.urgent_fraction))
            cap = min(cap, available)
            if minimum <= cap:
                amount = max(minimum, min(cap, int(value * self.bid_fraction)))
                if urgent:
                    amount = max(minimum, min(cap, int(engine.starting_balance * self.urgent_fraction)))
                return auction.store_id, amount
        return scored[0][1].store_id, None

    def act_playing(self, engine: Engine) -> None:
        team = engine.teams[self.team_id]
        duration = engine.max_duration_ticks()
        suppliers = sorted(engine.map.suppliers, key=lambda s: (s.price_per_unit, -s.capacity_per_tick))
        for sid in sorted(team.owned_stores):
            store = engine.map.stores[sid]
            supplier = suppliers[0]
            reservation = sum(s.price_per_unit for s in suppliers) / len(suppliers) * engine.rules.demand_elasticity_k
            target_price = max(1, int((reservation + supplier.price_per_unit) / 2))
            rating = engine.store_rating[sid]
            if rating < engine.rules.initial_rating:
                target_price = max(1, int(target_price * 0.94))
            elif rating > engine.rules.initial_rating + 0.7:
                target_price = int(target_price * 1.04)
            engine.set_price(self.team_id, sid, target_price)
            if duration < 2 or engine.tick >= engine.playing_ticks - 2:
                continue
            live = [c for c in team.contracts.values()
                    if c.store_id == sid and c.status in ("QUEUED", "ACTIVE")]
            if any(c.end_tick > engine.tick + 1 for c in live):
                continue
            target_qty = min(store.shelf_capacity // 2, supplier.capacity_per_tick,
                             max(1, team.balance // max(1, supplier.price_per_unit * duration)))
            if target_qty > 0:
                engine.sign_contract(self.team_id, sid, supplier.id, target_qty,
                                     supplier.price_per_unit, duration)


class FastAdaptiveInvestor(DynamicEconomist):
    """Reacts aggressively to changing bids and qualification risk."""
    bid_fraction = 0.72
    reserve_fraction = 0.16
    urgent_fraction = 0.70


class ConservativeInvestor(DynamicEconomist):
    """Protects operating cash and requires stronger expected incremental return."""
    bid_fraction = 0.30
    reserve_fraction = 0.36
    urgent_fraction = 0.42


class ZonePortfolio(DynamicEconomist):
    """Targets unique population coverage when expanding beyond the first store."""

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        team = engine.teams[self.team_id]
        if not team.owned_stores:
            return super().decide_auction(engine)
        candidates = [a for a in engine.open_rounds
                      if not (a.high_bid and a.high_bid.team_id == self.team_id)]
        if not candidates or len(team.owned_stores) >= engine.max_stores_per_team:
            return (candidates[0].store_id if candidates else 0), None
        covered = {zid for sid in team.owned_stores for zid in engine.map.stores[sid].zone_ids}
        unowned = sum(owner == -1 for owner in engine.store_owner)
        unqualified = sum(not t.owned_stores for t in engine.teams.values())
        scored = []
        for auction in candidates:
            store = engine.map.stores[auction.store_id]
            new_population = sum(engine.map.zones[zid].population for zid in store.zone_ids
                                 if zid not in covered)
            if new_population == 0:
                continue
            profit = _store_profit_estimate(engine, self.team_id, store.id)
            score = profit * (0.55 + 0.45 * new_population /
                              max(1, sum(engine.map.zones[z].population for z in store.zone_ids)))
            scored.append((score, auction))
        if not scored:
            return candidates[0].store_id, None
        score, auction = max(scored, key=lambda x: x[0])
        if unowned <= unqualified + 2:
            return auction.store_id, None
        minimum = max(engine.rules.auction_min_bid,
                      auction.high_bid.amount + 1 if auction.high_bid else 1)
        cap = min(int(score * 0.35), team.balance - int(engine.starting_balance * 0.30),
                  engine.rules.auction_max_bid)
        return (auction.store_id, max(minimum, min(cap, int(score * 0.35)))) if minimum <= cap else (auction.store_id, None)


STYLES = {
    "strong": StrongBot,
    "adaptive": AdaptiveBot,
    "high_bidder": HighBidder,
    "price_cutter": PriceCutter,
    "supplier_hoarder": SupplierHoarder,
    "multi_supplier": MultiSupplier,
    "style_switcher": StyleSwitcher,
    "sloppy": SloppyBidder,
    "dynamic_economist": DynamicEconomist,
    "fast_adaptive": FastAdaptiveInvestor,
    "conservative_investor": ConservativeInvestor,
    "zone_portfolio": ZonePortfolio,
}
