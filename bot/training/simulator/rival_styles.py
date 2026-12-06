"""Distinct legal rule opponents for stress tests and held-out tournaments.

These are deliberately separate from the training expert. A holdout result
means more when the opponent does not follow the expert's own rules.
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from .engine import Engine
from .rules import java_round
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


# ---------------------------------------------------------------- research catalog
# Port of research/strategy/scripts/champion/champ.py (and the tournament archetypes) onto
# this Engine. Only public data and the bot's own state are read. Money settings are
# fractions of the starting balance so they hold on other maps and settings.

def _willing(engine: Engine, customers: list[int], price: float) -> int:
    frac = max(0.0, 1 - price / engine._reservation_price) if price > 0 else 1.0
    return sum(java_round(java_round(c * engine.rules.demand_per_customer) * frac) for c in customers)


def _customers(engine: Engine, team_id: int, sid: int) -> list[int]:
    out = []
    for zid in engine.map.stores[sid].zone_ids:
        zone = engine.map.zones[zid]
        total = sum(engine.store_rating[s] for s in zone.store_ids
                    if s == sid or engine.store_owner[s] != -1)
        out.append(java_round(zone.population * engine.store_rating[sid] / total) if total > 0 else 0)
    return out


@lru_cache(maxsize=65536)
def _best_price_cached(R: float, dpc: float, customers: tuple, unit_cost: float, cap: int) -> int:
    # Same arithmetic as max(range(1, R+1), key=(p-c)*min(willing(p), cap)); argmax keeps the first maximum.
    p = np.arange(1, int(R) + 1)
    frac = np.maximum(0.0, 1 - p / R)
    base = np.array([java_round(c * dpc) for c in customers], dtype=np.float64)
    willing = np.floor(base[:, None] * frac + 0.5).sum(axis=0)
    return int(p[np.argmax((p - unit_cost) * np.minimum(willing, cap))])


def _best_price(engine: Engine, customers: list[int], unit_cost: float, cap: int) -> int:
    return _best_price_cached(engine._reservation_price, engine.rules.demand_per_customer, tuple(customers), unit_cost, cap)


class CatalogBot(StrongBot):
    """Configurable bot; every catalog strategy is a subclass that changes CFG."""

    CFG = dict(
        # auction
        timing="snipe",        # snipe: only near the deadline | open: answer every outbid
        open_boost=True,       # open timing: raise faster than the step so the cap is reached in time
        snipe_ms=1100,         # must exceed the 1000 ms decision step of the training loop
        step_frac=0.08,        # raise over the high bid
        jump_when_securing=True,
        dnq="all",             # scarcity basis: all storeless rivals | strong bidders | none
        secure_first=False, secure_frac=0.65, secure2=False, margin_rounds=2,
        patience=1.0,          # discount for what could still be bought later
        shade=0.6, reserve_frac=0.15, cheap_frac=0.025, max_bid_frac=1.0, max_stores=2,
        selection="marginal",  # marginal | monopoly | bigzone
        top_k=8, monopoly_bonus=0.5, max_rivals=0.9,
        read_rivals=False,
        # pricing
        price_offset=0, undercut=0, start_offset=None, ramp_ticks=20, shield=True,
        # supply
        premium=1, buffer=1.03, headroom=0.25, n_suppliers=1, max_duration=None, qty_frac=1.0,
        cycle=True, endgame=True,
    )

    def __init__(self, team_id: int, **over):
        super().__init__(team_id)
        unknown = set(over) - set(self.CFG)
        if unknown:
            raise TypeError(f"unknown settings {sorted(unknown)}")
        self.cfg = {**CatalogBot.CFG, **type(self).CFG, **over}
        self.avoid_teams: set[int] = set()  # never outbid a round led by one of these teams
        self._bad_suppliers: dict[int, int] = {}

    # ------------------------------------------------------------ auction

    def _value(self, engine: Engine, sid: int, owned: set[int], remaining: set[int]) -> float:
        """Expected operating profit of the store for the whole game."""
        cfg, m = self.cfg, engine.map
        c = engine._min_supplier_price
        R = engine._reservation_price
        price = (R + c) / 2
        per_customer = engine.rules.demand_per_customer * max(0.0, 1 - price / R)
        # 0.62: calibration of the research valuation against realised profit
        profit = 0.62 * per_customer * (price - c)
        if cfg["selection"] == "bigzone":
            customers = 0.5 * sum(m.zones[z].population for z in m.stores[sid].zone_ids)
            return profit * customers * engine.playing_ticks * 0.96
        slots = sum(max(0, engine.max_stores_per_team - len(t.owned_stores)) for t in engine.teams.values())
        unsold = sum(o == -1 for o in engine.store_owner)
        p_own = min(1.0, slots / max(1, unsold))
        customers, worst = 0.0, 0.0
        for zid in m.stores[sid].zone_ids:
            mine, rivals = 0, 0.0
            for s in m.zones[zid].store_ids:
                if s == sid:
                    continue
                if s in owned:
                    mine += 1
                elif engine.store_owner[s] != -1:
                    rivals += 1
                elif s in remaining or engine.round_for_store(s):
                    rivals += p_own
            before = mine + rivals
            share_before = mine / before if before > 0 else 0.0
            customers += m.zones[zid].population * ((mine + 1) / (before + 1) - share_before)
            worst = max(worst, rivals)
        customers = min(customers, m.stores[sid].shelf_capacity / max(0.05, per_customer))
        value = profit * customers * engine.playing_ticks * 0.96
        if cfg["selection"] == "monopoly":
            value *= 1 + cfg["monopoly_bonus"] if worst <= cfg["max_rivals"] else 0.85
        return value

    def _cap(self, engine: Engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        """(highest amount worth paying for this round, whether it secures a needed store)."""
        cfg, team = self.cfg, engine.teams[self.team_id]
        start = engine.starting_balance
        slots = min(cfg["max_stores"], engine.max_stores_per_team) - len(owned)
        if slots <= 0:
            return 0, False
        value = self._value(engine, auction.store_id, owned, remaining)
        reserve = int(cfg["reserve_frac"] * start)
        budget = team.balance - reserve * slots
        rivals = [t for i, t in engine.teams.items() if i != self.team_id]
        rival_slots = sum(max(0, engine.max_stores_per_team - len(t.owned_stores)) for t in rivals)
        alternative = 0.0
        if cfg["patience"] > 0 and len(remaining) - rival_slots >= slots:
            later = sorted((self._value(engine, s, owned, remaining) for s in remaining), reverse=True)
            if later:
                alternative = later[min(len(later) - 1, rival_slots + slots - 1)]
        cap = cfg["shade"] * (value - cfg["patience"] * alternative)
        cheap = cfg["cheap_frac"] * start
        if cap < cheap and value > 0:
            cap = min(cheap, cfg["shade"] * value)
        cap = max(0.0, min(cap, budget, cfg["max_bid_frac"] * start))

        secure_frac = cfg["secure_frac"]
        if cfg["read_rivals"]:
            biggest = max((max(b, default=0) for i, b in engine.public_memory.bids.items()
                           if i != self.team_id), default=0)
            if biggest > 0.15 * start:  # rivals pay up: secure with a higher ceiling
                secure_frac = min(0.95, secure_frac + 0.3)
        secure = False
        if not owned or (cfg["secure2"] and len(owned) == 1):
            if cfg["secure_first"] and not owned:
                secure = True
            elif cfg["dnq"] != "none":
                if cfg["dnq"] == "all" and not owned:
                    demand = sum(not t.owned_stores for t in rivals)
                else:
                    threshold = max(0.02 * start, 0.5 * cap)
                    demand = sum(max(0, engine.max_stores_per_team - len(t.owned_stores))
                                 for i, t in engine.teams.items() if i != self.team_id
                                 and max(engine.public_memory.bids.get(i, ()), default=0) >= threshold)
                secure = len(remaining) < max(demand + cfg["margin_rounds"], cfg["margin_rounds"])
            if secure:
                limit = budget + reserve if not owned else budget
                cap = max(cap, min(limit, secure_frac * value))
                if not owned and len(remaining) <= 1:  # last chance: a store is required to be ranked
                    cap = max(cap, team.balance - 0.05 * start)
        richest = max((t.balance for t in rivals if len(t.owned_stores) < engine.max_stores_per_team),
                      default=0)
        return int(max(0, min(cap, richest + 1, team.balance, engine.rules.auction_max_bid))), secure

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        cfg, team = self.cfg, engine.teams[self.team_id]
        rounds = engine.open_rounds
        if not rounds:
            return 0, None
        passed = (rounds[0].store_id, None)
        owned = set(team.owned_stores)
        if len(owned) >= min(cfg["max_stores"], engine.max_stores_per_team):
            return passed
        last = engine._last_bid_attempt.get(self.team_id)
        if last is not None and engine.now_ms - last < engine.rules.auction_bid_cooldown_ms:
            return passed
        auctioned = {r.store_id for r in engine.auction_rounds.values()}
        remaining = {s for z in engine.map.zones for s in z.store_ids} - auctioned
        top = None
        if cfg["selection"] == "bigzone":
            population = {s.id: sum(engine.map.zones[z].population for z in s.zone_ids)
                          for s in engine.map.stores}
            top = set(sorted(population, key=lambda s: -population[s])[:int(cfg["top_k"])])
        best = None
        for auction in rounds:
            high = auction.high_bid
            left = auction.ends_at_ms - engine.now_ms
            if left <= 0 or (high and (high.team_id == self.team_id or high.team_id in self.avoid_teams)):
                continue
            if cfg["timing"] == "snipe" and left > cfg["snipe_ms"]:
                continue
            if top is not None and auction.store_id not in top and (owned or len(remaining) > 6):
                continue
            current = high.amount if high else 0
            cap, secure = self._cap(engine, auction, owned, remaining)
            minimum = max(engine.rules.auction_min_bid, current + 1)
            if cap < minimum:
                continue
            step = max(1, int(current * cfg["step_frac"]) + 50)
            if cfg["timing"] == "open" and cfg["open_boost"]:  # rounds never extend: raise fast enough to reach the cap
                step = max(step, int((cap - current) / max(1.0, (left - 300) / 700)))
            amount = min(cap, current + step)
            if secure and cfg["jump_when_securing"]:
                amount = cap
            amount = max(minimum, int(amount))
            if best is None or cap - current > best[0]:
                best = (cap - current, auction.store_id, amount)
        return (best[1], best[2]) if best else passed

    # ------------------------------------------------------------ playing

    def _last_delivery(self, contract, ticks: int) -> int:
        if self.cfg["cycle"] and contract.end_tick <= ticks - 1:
            return contract.end_tick - 1  # cancelled after tick end_tick - 1
        return contract.end_tick

    def _live(self, engine: Engine):
        return [c for c in engine.teams[self.team_id].contracts.values()
                if c.status in ("QUEUED", "ACTIVE")]

    def _price_offset(self, engine: Engine, sid: int) -> int:
        cfg = self.cfg
        offset = cfg["price_offset"]
        if cfg["start_offset"] is not None:
            progress = min(1.0, engine.tick / max(1, cfg["ramp_ticks"]))
            offset = round(cfg["start_offset"] + (offset - cfg["start_offset"]) * progress)
        if cfg["undercut"] and any(engine.store_owner[s] not in (-1, self.team_id)
                                   for z in engine.map.stores[sid].zone_ids for s in engine.map.zones[z].store_ids):
            offset -= cfg["undercut"]  # another seller shares a zone
        if cfg["read_rivals"]:
            mine = engine.store_rating[sid]
            if any(engine.store_owner[s] not in (-1, self.team_id) and engine.store_rating[s] >= mine - 0.5
                   for z in engine.map.stores[sid].zone_ids for s in engine.map.zones[z].store_ids):
                offset -= 6  # a rival in my zone is close in rating: fight for share
        return offset

    def act_playing(self, engine: Engine) -> None:
        cfg, team = self.cfg, engine.teams[self.team_id]
        t, ticks = engine.tick, engine.playing_ticks
        penalty = engine.rules.contract_cancel_penalty_percent / 100
        R = engine._reservation_price
        for c in self._live(engine):
            if c.status == "QUEUED" and t > c.submitted_tick:
                engine.cancel_contract(self.team_id, c.id)
                self._bad_suppliers[c.supplier_id] = t + 2
            elif cfg["cycle"] and c.status == "ACTIVE" and c.end_tick - 1 == t and c.end_tick <= ticks - 1:
                engine.cancel_contract(self.team_id, c.id)
        live = self._live(engine)
        reserved = [0] * len(engine.map.suppliers)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick
        duration = engine.max_duration_ticks()
        list_price = engine._min_supplier_price + cfg["premium"]
        if cfg["cycle"] and duration >= 3:
            unit_cost = list_price * (duration - 2 * (1 - penalty)) / (duration - 2)
        else:
            unit_cost = list_price * duration / max(1, duration - 1)

        for sid in sorted(team.owned_stores):
            customers = _customers(engine, self.team_id, sid)
            shelf = engine.map.stores[sid].shelf_capacity
            stock = engine.store_stock[sid]
            arriving = sum(c.quantity_per_tick for c in live
                           if c.store_id == sid and c.status == "ACTIVE" and c.start_tick is not None
                           and c.start_tick + 1 <= t + 1 <= self._last_delivery(c, ticks))
            if cfg["endgame"] and t >= ticks - 1:
                price = _best_price(engine, customers, engine._min_supplier_price, max(1, stock + arriving))
                engine.set_price(self.team_id, sid, max(1, price))
                continue
            normal = max(1, _best_price(engine, customers, unit_cost, shelf) + self._price_offset(engine, sid))
            demand = _willing(engine, customers, normal)
            price = normal
            if cfg["shield"]:
                available = stock + arriving
                if available <= 0:
                    price = math.ceil(R)  # nobody wants to buy: no stock-out rating penalty
                elif available < demand:
                    while price < R and _willing(engine, customers, price) > available:
                        price += 1
            if price != engine.store_price[sid]:
                engine.set_price(self.team_id, sid, int(price))
            self._supply(engine, sid, demand, normal, reserved)

    def _supply(self, engine: Engine, sid: int, demand: int, price: int, reserved: list[int]) -> None:
        cfg, team = self.cfg, engine.teams[self.team_id]
        t, ticks = engine.tick, engine.playing_ticks
        longest = engine.max_duration_ticks()
        if cfg["max_duration"]:
            longest = min(longest, max(2, int(cfg["max_duration"])))
        if longest < 2 or t + 2 > ticks or demand <= 0:
            return
        shelf = engine.map.stores[sid].shelf_capacity
        target = min(shelf, math.ceil(demand * cfg["buffer"]))
        horizon = min(ticks, t + longest) if cfg["endgame"] else t + longest
        delivered = {}
        for c in self._live(engine):
            if c.store_id != sid:
                continue
            first = c.start_tick + 1 if c.status == "ACTIVE" else t + 2
            for k in range(max(first, t + 1), self._last_delivery(c, ticks) + 1):
                delivered[k] = delivered.get(k, 0) + c.quantity_per_tick
        carry, gaps = engine.store_stock[sid], {}
        for k in range(t + 1, horizon + 1):
            available = carry + delivered.get(k, 0)
            if k >= t + 2:
                gaps[k] = max(0, target - available)
            on_shelf = min(shelf, available)
            carry = on_shelf - min(demand, on_shelf)
        first_gap = gaps.get(t + 2, 0)
        if first_gap < max(4, 0.05 * demand):
            return
        penalty = engine.rules.contract_cancel_penalty_percent / 100
        options = []  # (cost per useful tick, duration, quantity, useful ticks, refunded ticks)
        for d in range(2, longest + 1):
            end = t + d
            if cfg["endgame"] and end > ticks:
                useful, refunded = range(t + 2, ticks + 1), d - (ticks - (t + 1))
            elif cfg["cycle"] and end <= ticks - 1 and d >= 3:
                useful, refunded = range(t + 2, end), 2
            else:
                useful, refunded = range(t + 2, end + 1), 0
            if not useful or any(k not in gaps for k in useful):
                continue
            quantity = min(gaps[k] for k in useful)
            if quantity < 0.6 * first_gap:
                continue
            cost = (d - (1 - penalty) * refunded) / len(useful)
            options.append(((round(cost, 3), -d), d, quantity, len(useful), refunded))
        if not options:
            return
        options.sort()
        cheapest = engine._min_supplier_price + cfg["premium"]
        _, d, quantity, useful, refunded = next(
            (o for o in options if o[2] * cheapest * o[1] <= team.balance), options[0])
        quantity = max(1, int(quantity * cfg["qty_frac"]))
        per_supplier = math.ceil(quantity / max(1, int(cfg["n_suppliers"])))
        prices = sorted({s.price_per_unit for s in engine.map.suppliers})
        for s in sorted(engine.map.suppliers, key=lambda s: (
                s.price_per_unit, engine.supplier_used_capacity[s.id] - s.capacity_per_tick)):
            if quantity <= 0:
                break
            if self._bad_suppliers.get(s.id, -1) >= t:
                continue
            # never order more than the supplier's free capacity: the order would stay QUEUED
            free = (s.capacity_per_tick - engine.supplier_used_capacity[s.id] - reserved[s.id]
                    - int(cfg["headroom"] * s.capacity_per_tick))
            if free < 4:
                continue
            take = min(quantity, per_supplier, free)
            offered = s.price_per_unit + int(cfg["premium"])
            higher = [p for p in prices if p > s.price_per_unit]
            if higher:
                offered = min(offered, higher[0])
            if (offered * take * d - offered * take * refunded * (1 - penalty)) / max(1, take * useful) >= price:
                continue
            if offered * take * d > team.balance:
                take = team.balance // (offered * d)
                if take < 4:
                    return
            if engine.sign_contract(self.team_id, sid, s.id, int(take), int(offered), d) is not None:
                reserved[s.id] += take
                quantity -= take


class Champion(CatalogBot):
    """All winning tactics S1-S13 with the settings from the ablation."""


class DnqGuard(CatalogBot):
    """Secures a store only against rivals that showed they pay; keeps more cash."""
    CFG = dict(dnq="strong", secure_frac=0.85, reserve_frac=0.25, jump_when_securing=False)


class SecureFirst(CatalogBot):
    """Buys the first store as early as possible, answering every outbid."""
    CFG = dict(timing="open", secure_first=True, patience=0.0, secure_frac=0.7)


class Sniper(CatalogBot):
    """Bids only near the deadline, with small raises."""
    CFG = dict(patience=0.0, shade=0.65, step_frac=0.05, jump_when_securing=False)


class BargainHunter(CatalogBot):
    """Waits for uncontested stores and pays little."""
    CFG = dict(shade=0.4, cheap_frac=0.03, secure_frac=0.6, jump_when_securing=False)


class TwoStore(CatalogBot):
    """Makes the second store a goal and secures it like the first."""
    CFG = dict(secure2=True, secure_frac=0.6, reserve_frac=0.12)


class MonopolyHunter(CatalogBot):
    """Pays for zones with no expected rival and prices high there."""
    CFG = dict(selection="monopoly", shade=0.75, patience=0.0, price_offset=6)


class BigZoneFighter(CatalogBot):
    """Fights for the biggest zones and undercuts on price."""
    CFG = dict(selection="bigzone", top_k=8, max_bid_frac=0.4, patience=0.0, shade=0.85, reserve_frac=0.10, price_offset=-8)


class MarginShield(CatalogBot):
    """Sells above the demand-optimal price with a small supply buffer."""
    CFG = dict(price_offset=8, buffer=0.95)


class QueueJumper(CatalogBot):
    """Pays more for supplier priority and keeps no capacity headroom."""
    CFG = dict(premium=3, headroom=0.0, qty_frac=0.9)


class LeanJit(CatalogBot):
    """Short contracts spread over two suppliers."""
    CFG = dict(max_duration=3, n_suppliers=2, buffer=1.0, cycle=False)


class CashFortress(CatalogBot):
    """One cheap store and a large cash reserve."""
    CFG = dict(max_stores=1, max_bid_frac=0.25, reserve_frac=0.30)


class RivalReader(CatalogBot):
    """Raises its ceiling against big bidders and undercuts a rival close in rating."""
    CFG = dict(read_rivals=True, secure_frac=0.6, jump_when_securing=False)


class ValueBidderBot(CatalogBot):
    """Research archetype: patient value bidding, no qualification safety."""
    CFG = dict(timing="open", dnq="none", jump_when_securing=False, undercut=3, shield=False, cycle=False)


class ValueAggressive(CatalogBot):
    """Research archetype: pays most of the store value."""
    CFG = dict(timing="open", dnq="none", shade=0.85, patience=0.5, reserve_frac=0.12, jump_when_securing=False, undercut=3, shield=False, cycle=False)


class AdaptiveSnipe(CatalogBot):
    """Research archetype: scarcity-aware sniper."""
    CFG = dict(dnq="strong", secure_frac=0.85, jump_when_securing=False, undercut=3, shield=False, cycle=False)


class AdaptiveIncremental(CatalogBot):
    """Research archetype: scarcity-aware, answers every outbid."""
    CFG = dict(timing="open", dnq="strong", secure_frac=0.85, jump_when_securing=False, undercut=3, shield=False, cycle=False)


# ---------------------------------------------------------------- tuned at 500 ticks
# Settings from openspec/changes/catalog-strategies/tune500/results/, only for the bots proven better
# than their original. New keys only: the originals are unchanged (the experts imitate them).


class QueueJumperT500(QueueJumper):
    """QueueJumper with settings tuned for 500 playing ticks."""
    CFG = dict(QueueJumper.CFG,
        shade=0.4271, patience=0.9438, secure_frac=0.7279, margin_rounds=2,
        reserve_frac=0.0803, max_bid_frac=0.5927, step_frac=0.1584, cheap_frac=0.0163,
        price_offset=-9, premium=4, buffer=1.1336, headroom=0.0,
        qty_frac=0.9989,
    )


class BargainHunterT500(BargainHunter):
    """BargainHunter with settings tuned for 500 playing ticks."""
    CFG = dict(BargainHunter.CFG,
        shade=0.3631, patience=1.0212, secure_frac=0.5937, margin_rounds=2,
        reserve_frac=0.1261, max_bid_frac=0.6119, step_frac=0.1061, cheap_frac=0.0291,
        price_offset=-6, premium=2, buffer=1.2097, headroom=0.1708,
        qty_frac=0.9523,
    )


class AdaptiveSnipeT500(AdaptiveSnipe):
    """AdaptiveSnipe with settings tuned for 500 playing ticks."""
    CFG = dict(AdaptiveSnipe.CFG,
        shade=0.6422, patience=1.3543, secure_frac=0.8447, margin_rounds=3,
        reserve_frac=0.138, max_bid_frac=0.7799, step_frac=0.1058, cheap_frac=0.0109,
        price_offset=-6, premium=1, buffer=1.0858, headroom=0.1406,
        qty_frac=0.9878,
    )


class SniperT500(Sniper):
    """Sniper with settings tuned for 500 playing ticks."""
    CFG = dict(Sniper.CFG,
        shade=0.7683, patience=0.0169, secure_frac=0.7402, margin_rounds=3,
        reserve_frac=0.2391, max_bid_frac=1.0, step_frac=0.1099, cheap_frac=0.0261,
        price_offset=-9, premium=0, buffer=1.0531, headroom=0.1038,
        qty_frac=0.9046,
    )


class LeanJitT500(LeanJit):
    """LeanJit with settings tuned for 500 playing ticks."""
    CFG = dict(LeanJit.CFG,
        shade=0.4955, patience=0.7643, secure_frac=0.6721, margin_rounds=1,
        reserve_frac=0.1202, max_bid_frac=0.9593, step_frac=0.0961, cheap_frac=0.02,
        price_offset=-9, premium=1, buffer=0.8, headroom=0.0917,
        qty_frac=1.0, max_duration=7, n_suppliers=2,
    )

# Rule bots of the strategy catalog (openspec/changes/catalog-strategies).
CATALOG = ("champion", "dnq_guard", "secure_first", "sniper", "bargain_hunter", "two_store",
           "monopoly_hunter", "bigzone_fighter", "margin_shield", "queue_jumper", "lean_jit",
           "cash_fortress", "rival_reader", "value", "value_aggr", "adaptive_snipe", "adaptive_inc")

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
    "champion": Champion,
    "dnq_guard": DnqGuard,
    "secure_first": SecureFirst,
    "sniper": Sniper,
    "bargain_hunter": BargainHunter,
    "two_store": TwoStore,
    "monopoly_hunter": MonopolyHunter,
    "bigzone_fighter": BigZoneFighter,
    "margin_shield": MarginShield,
    "queue_jumper": QueueJumper,
    "lean_jit": LeanJit,
    "cash_fortress": CashFortress,
    "rival_reader": RivalReader,
    "value": ValueBidderBot,
    "value_aggr": ValueAggressive,
    "adaptive_snipe": AdaptiveSnipe,
    "adaptive_inc": AdaptiveIncremental,
    "queue_jumper_t500": QueueJumperT500,
    "bargain_hunter_t500": BargainHunterT500,
    "adaptive_snipe_t500": AdaptiveSnipeT500,
    "sniper_t500": SniperT500,
    "lean_jit_t500": LeanJitT500,
}


# Bots built from the practice-server logs; they add themselves to STYLES.
from bot.training.simulator import live_styles  # noqa: E402,F401
from bot.training.simulator.apex_bot import ApexBot  # noqa: E402

STYLES["apex"] = ApexBot
from .apex_closeout import ApexCloseout
STYLES["apex_closeout"] = ApexCloseout
try:
    from bot.training.simulator import counter_bot  # noqa: E402,F401  (adds counter, playbot_* to STYLES)
except ImportError:  # live_styles was imported first and is not finished: it loads counter_bot at its end
    pass
from bot.training.simulator import learner_bot  # noqa: E402,F401  (adds "learner" to STYLES)
