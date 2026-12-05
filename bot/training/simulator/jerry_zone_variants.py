"""Jerry's isolated 500-tick zone-control candidates.

These are deliberately separate from Kayus's live_styles.py. They reuse its
pricing and supply policy, while replacing the second-store auction rule so
overlapping stores can be tested instead of being rejected outright.
"""
from __future__ import annotations

from bot.training.simulator.live_styles import Winner
from bot.training.simulator.rival_styles import CatalogBot, STYLES


class _ZoneCandidate(Winner):
    """Keep Winner's qualifying first-store plan; price store two by rating share."""

    CFG = dict(Winner.CFG, late_rounds=24)

    def _value(self, engine, sid: int, owned: set[int], remaining: set[int]) -> float:
        """Estimate store value from the engine's rating-weighted customer split."""
        m, team_id = engine.map, self.team_id
        rival_slots = sum(max(0, engine.max_stores_per_team - len(team.owned_stores))
                          for i, team in engine.teams.items() if i != team_id)
        unsold = sum(owner == -1 for owner in engine.store_owner)
        p_rival = min(1.0, rival_slots / max(1, unsold))
        added_share = 0.0
        for zid in m.stores[sid].zone_ids:
            own_rating = 0.0
            total_rating = 0.0
            for other in m.zones[zid].store_ids:
                if other == sid:
                    continue
                owner = engine.store_owner[other]
                if owner != -1:
                    rating = engine.store_rating[other]
                    total_rating += rating
                    if owner == team_id:
                        own_rating += rating
                elif other in remaining or engine.round_for_store(other):
                    # The other not-yet-owned outlets are potential rivals.
                    total_rating += p_rival * engine.rules.initial_rating
            new_rating = engine.rules.initial_rating
            new_total = total_rating + new_rating
            before_share = own_rating / total_rating if total_rating > 0 else 0.0
            after_share = (own_rating + new_rating) / new_total if new_total > 0 else 0.0
            added_share += m.zones[zid].population * max(0.0, after_share - before_share)

        cost = engine._min_supplier_price
        reservation = engine._reservation_price
        price = (reservation + cost) / 2
        per_customer = engine.rules.demand_per_customer * max(0.0, 1 - price / reservation)
        per_customer_profit = 0.62 * per_customer * (price - cost)
        max_customers = m.stores[sid].shelf_capacity / max(0.05, per_customer)
        return per_customer_profit * min(added_share, max_customers) * engine.playing_ticks * 0.96

    def _cap(self, engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        if not owned:
            return Winner._cap(self, engine, auction, owned, remaining)
        if len(remaining) > self.cfg["late_rounds"]:
            # The real-game leaders often waited until the last part of the
            # auction sequence for store two. Keep early bids deliberately low.
            return min(int(0.03 * engine.starting_balance), engine.teams[self.team_id].balance), False
        # Winner._cap rejects any second store sharing one of our zones. Use the
        # catalog marginal-value cap for store two, which permits overlap.
        return CatalogBot._cap(self, engine, auction, owned, remaining)


class ZoneShare(_ZoneCandidate):
    """Permit overlap and use the simulator's expected incremental zone share."""

    CFG = dict(_ZoneCandidate.CFG, selection="marginal", shade=0.72,
               patience=0.4, secure2=True)


class PopulationControl(_ZoneCandidate):
    """Boost second-store value by the rating-weighted share in common zones."""

    CFG = dict(_ZoneCandidate.CFG, selection="marginal", shade=0.74,
               patience=0.25, secure2=True, control_bonus=0.75)

    def _value(self, engine, sid: int, owned: set[int], remaining: set[int]) -> float:
        value = super()._value(engine, sid, owned, remaining)
        if not owned or value <= 0:
            return value
        zones = set(engine.map.stores[sid].zone_ids)
        already = {z for old in owned for z in engine.map.stores[old].zone_ids}
        # Reward the marginal store for adding our second seat in a populated
        # shared zone. The underlying CatalogBot value still estimates the
        # expected share gain and accounts for future rival ownership.
        shared_population = sum(engine.map.zones[z].population for z in zones & already)
        total_population = sum(engine.map.zones[z].population for z in zones)
        concentration = shared_population / max(1, total_population)
        return value * (1.0 + self.cfg["control_bonus"] * concentration)


class OverlapCompound(_ZoneCandidate):
    """Favor pairs whose second store shares a dense zone and adds a new zone."""

    CFG = dict(_ZoneCandidate.CFG, selection="marginal", shade=0.72,
               patience=0.3, secure2=True, overlap_bonus=0.9)

    def _value(self, engine, sid: int, owned: set[int], remaining: set[int]) -> float:
        value = super()._value(engine, sid, owned, remaining)
        if not owned or value <= 0:
            return value
        zones = set(engine.map.stores[sid].zone_ids)
        old_zones = {z for old in owned for z in engine.map.stores[old].zone_ids}
        shared = zones & old_zones
        added = zones - old_zones
        shared_pop = sum(engine.map.zones[z].population for z in shared)
        added_pop = sum(engine.map.zones[z].population for z in added)
        # This favors a true compound pair (shared market plus new reach), not
        # a duplicate footprint with no extra zone coverage.
        compoundness = min(shared_pop, added_pop) / max(1, shared_pop + added_pop)
        return value * (1.0 + self.cfg["overlap_bonus"] * compoundness)


class ThreeStoreZoneControl(_ZoneCandidate):
    """Test a majority in zones with only three stores, even at lower population."""

    CFG = dict(_ZoneCandidate.CFG, selection="marginal", shade=0.72,
               patience=0.25, secure2=True, majority_bonus=0.8)

    def _cap(self, engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        if owned:
            return super()._cap(engine, auction, owned, remaining)
        cap, secure = Winner._cap(self, engine, auction, owned, remaining)
        zones = engine.map.stores[auction.store_id].zone_ids
        total_population = sum(engine.map.zones[z].population for z in zones)
        majority_population = sum(
            engine.map.zones[z].population for z in zones
            if len(engine.map.zones[z].store_ids) == 3 and any(
                sid != auction.store_id and engine.store_owner[sid] == -1
                and (sid in remaining or engine.round_for_store(sid))
                for sid in engine.map.zones[z].store_ids))
        bonus = self.cfg["majority_bonus"] * majority_population / max(1, total_population)
        return min(engine.teams[self.team_id].balance, int(cap * (1 + bonus))), secure

    def _value(self, engine, sid: int, owned: set[int], remaining: set[int]) -> float:
        value = super()._value(engine, sid, owned, remaining)
        if not owned or value <= 0:
            return value
        bonus_pop = 0.0
        for zid in engine.map.stores[sid].zone_ids:
            zone = engine.map.zones[zid]
            own_before = sum(store in owned for store in zone.store_ids)
            after = own_before + 1
            if len(zone.store_ids) == 3 and after >= 2:
                bonus_pop += zone.population
        denominator = sum(engine.map.zones[z].population for z in engine.map.stores[sid].zone_ids)
        majority_share = bonus_pop / max(1, denominator)
        return value * (1.0 + self.cfg["majority_bonus"] * majority_share)


ZONE_VARIANTS = {
    "zone_share": ZoneShare,
    "population_control": PopulationControl,
    "overlap_compound": OverlapCompound,
    "three_store_control": ThreeStoreZoneControl,
}
STYLES.update(ZONE_VARIANTS)
