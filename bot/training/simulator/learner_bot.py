"""A bot whose rules can be switched on, off and tuned by a search (openspec/changes/catalog-strategies).

Auction: how valuable a store must be before it is worth bidding for as first or second one, and how much
to pay, as a function of its value, of how many good stores are still left and of the auction progress.
Price: an opening phase, a middle phase and an end phase; the middle one follows a fixed level, the zone
average (read from our own rating) or ApexBot's rule. Supply: ApexBot's planner, or a stock target with
contracts cancelled when they bring much more than is sold.

GENES lists every setting with its range, MODES every switch."""
from __future__ import annotations

import math

from .apex_bot import ApexBot, _customers_for_rating, _willing
from .engine import Engine
from .rival_styles import CatalogBot

MODES = {"price_mode": ("level", "zone", "apex", "curve", "tree"), "supply_mode": ("cover", "apex"),
         "bid_mode": ("snipe", "open")}
STAGES = (0, 10, 30, 60, 120, 250, 400, 480)  # playing ticks of a 500-tick game

GENES = {  # name: (low, high, default)
    # auction, first store: bid only if value/best >= min_first; cap = a + b*(value/best) + c*scarcity
    "min_first": (0.0, 1.0, 0.6), "first_a": (-0.6, 1.0, 0.1), "first_b": (0.0, 1.8, 0.75),
    "first_scarcity": (-0.3, 0.4, 0.05),
    # second store
    "min_second": (0.0, 0.9, 0.35), "second_a": (-0.4, 0.7, 0.0), "second_b": (0.0, 1.4, 0.3),
    "overlap": (0.0, 1.0, 0.35),      # worth left of a zone we already sell in
    "second_wait": (0.0, 0.9, 0.2),   # share of the auction before a second store is bought at full price
    # late: rules for the first store stop being strict after this share of the auction
    "late_start": (0.4, 0.98, 0.75), "late_frac": (0.02, 0.8, 0.3),
    "reserve": (0.01, 0.3, 0.07),
    # price phases (levels are shares of the reservation price)
    "open_len": (0.0, 120.0, 20.0), "open_price": (0.4, 1.0, 0.85),
    "mid_price": (0.35, 0.75, 0.48), "mid_slope": (-0.12, 0.2, 0.05),  # level drifts from start to end
    "end_len": (0.0, 200.0, 80.0), "end_price": (0.4, 0.85, 0.62),
    "rating_gain": (-0.06, 0.08, 0.01),  # level mode: price per rating point above 4
    "under": (-0.2, 0.3, 0.03), "over": (-0.15, 0.5, 0.06), "target_rating": (1.5, 5.0, 4.5),  # zone mode
    "stock_high": (1.1, 7.0, 2.5), "stock_cut": (0.0, 0.3, 0.03),  # too much stock: cut the price
    # supply
    "cover": (0.9, 3.5, 1.6), "duration": (2.0, 50.0, 50.0), "cancel_over": (1.0, 3.0, 1.3),
    "refill": (1.0, 20.0, 5.0), "premium": (0.0, 5.0, 0.5), "apex_buffer": (1.0, 2.0, 1.12),
    "cover_early": (0.5, 1.8, 1.0), "cover_late": (0.4, 1.6, 1.0),  # times `cover`
    # auction: the best locations, competition in the zone, the second store, the late bid
    "elite_share": (0.7, 1.0, 0.9), "elite_frac": (0.5, 0.97, 0.9), "first_max": (0.6, 0.97, 0.89),
    "crowd": (-0.05, 0.2, 0.03),      # value lost for every rival store sharing a zone
    "forced_frac": (0.4, 0.97, 0.9), "early_second": (0.0, 0.25, 0.03), "last_second": (0.0, 0.8, 0.35),
    "last_rounds": (1.0, 10.0, 3.0), "late_rounds": (10.0, 40.0, 33.0),
    "share_first": (0.2, 1.0, 1.0), "share_second": (0.0, 1.0, 0.5), "step": (0.05, 0.6, 0.25),
    # price: curve mode takes one level per stage; the rest adjusts any mode
    "p0": (0.35, 1.0, 0.72), "p10": (0.35, 0.9, 0.55), "p30": (0.35, 0.8, 0.5), "p60": (0.3, 0.75, 0.45),
    "p120": (0.3, 0.75, 0.45), "p250": (0.3, 0.8, 0.47), "p400": (0.35, 0.95, 0.62), "p480": (0.35, 0.95, 0.65),
    "low_rating": (-0.2, 0.15, -0.03), "high_rating": (-0.08, 0.2, 0.02), "per_rival": (-0.04, 0.03, 0.0),
    "adjust_early": (0.85, 1.25, 1.0), "adjust_mid": (0.85, 1.2, 1.0), "adjust_late": (0.85, 1.3, 1.0),
}

DEFAULT = {**{name: default for name, (_, _, default) in GENES.items()},
           "price_mode": "apex", "supply_mode": "apex", "bid_mode": "snipe"}


class LearnerBot(CatalogBot):
    CFG = dict(CatalogBot.CFG, timing="open", jump_when_securing=False, step_frac=0.12, snipe_ms=750)

    def __init__(self, team_id: int, genes: dict | None = None, **over):
        super().__init__(team_id, **over)
        self.g = {**DEFAULT, **(genes or {})}
        self.apex = ApexBot(team_id, buffer=self.g["apex_buffer"])
        self._values: dict[int, float] = {}
        self.cfg.update(timing=self.g["bid_mode"], step_frac=self.g["step"])

    def configure_open_bidding(self, no_snipe: bool, avoid_teams=()) -> None:
        """Live client: the way of bidding is a learned setting; a live game looks every 0.2 s."""
        self.avoid_teams = set(avoid_teams)
        self.cfg["snipe_ms"] = 700

    # ------------------------------------------------------------ auction

    def _value(self, engine: Engine, sid: int, owned_zones=()) -> float:
        total = 0.0
        for z in engine.map.stores[sid].zone_ids:
            zone = engine.map.zones[z]
            weight = self.g["overlap"] if z in owned_zones else 1.0
            total += weight * zone.population / len(zone.store_ids)
        return total

    def _rivals(self, engine: Engine, sid: int) -> int:
        zones = set(engine.map.stores[sid].zone_ids)
        return sum(1 for s in engine.map.stores
                   if s.id != sid and engine.store_owner[s.id] not in (-1, self.team_id) and zones & set(s.zone_ids))

    def _best(self, engine: Engine) -> float:
        if not self._values:
            self._values = {s.id: self._value(engine, s.id) for s in engine.map.stores if s.zone_ids}
        return max(self._values.values())

    def _left(self, engine: Engine, remaining: set[int]) -> set[int]:
        return {s for s in remaining if engine.store_owner[s] == -1}  # also right when joining late

    def _cap(self, engine: Engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        g, team, sid = self.g, engine.teams[self.team_id], auction.store_id
        start, best = engine.starting_balance, self._best(engine)
        left = self._left(engine, remaining)
        progress = 1.0 - len(left) / max(1, len(self._values))
        storeless = sum(not t.owned_stores for t in engine.teams.values())
        # how short good stores are: 1 = none left for the teams without a store, 0 = plenty
        good = sum(self._values[s] >= 0.6 * best for s in left)
        scarcity = 1.0 - min(1.0, good / max(1, storeless))
        crowd = max(0.0, 1.0 - g["crowd"] * self._rivals(engine, sid))
        last = len(left) <= g["last_rounds"]
        if not owned:
            if len(left) <= 3 or len(left) < storeless:  # a store is needed to be ranked
                return int(min(team.balance, g["forced_frac"] * start)), True
            rel = self._values[sid] / best * crowd
            if self._values[sid] >= g["elite_share"] * best:
                frac = g["elite_frac"]
            elif rel >= g["min_first"]:
                frac = min(g["first_max"], g["first_a"] + g["first_b"] * rel + g["first_scarcity"] * scarcity)
            elif progress >= g["late_start"]:
                frac = g["late_frac"] * rel
            else:
                return 0, False
            return int(min(team.balance, max(0.0, min(0.97, frac)) * start)), False
        if len(left) < storeless:
            return 0, False  # leave the last stores to teams that have none
        zones = {z for s in owned for z in engine.map.stores[s].zone_ids}
        rel = self._value(engine, sid, zones) / best * crowd
        if last:
            frac = max(g["last_second"] * rel, g["second_a"] + g["second_b"] * rel)
        elif rel < g["min_second"]:
            return 0, False
        else:
            frac = g["second_a"] + g["second_b"] * rel
            if len(left) > g["late_rounds"] or progress < g["second_wait"]:
                frac = min(frac, g["early_second"])
        spare = max(team.balance - g["reserve"] * start, 0.5 * team.balance)
        return int(min(max(0.0, min(0.9, frac)) * start, spare)), False

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        sid, amount = super().decide_auction(engine)
        auction = engine.round_for_store(sid)
        if amount is None or auction is None or self.cfg["timing"] != "snipe":
            return sid, amount
        owned = set(engine.teams[self.team_id].owned_stores)
        remaining = {s for z in engine.map.zones for s in z.store_ids} - {
            r.store_id for r in engine.auction_rounds.values()}
        if not owned and self._values and self._values[sid] >= self.g["min_first"] * self._best(engine):
            share = self.g["share_first"]
        elif len(self._left(engine, remaining)) <= self.g["last_rounds"]:
            share = self.g["share_second"]
        else:
            return sid, amount
        cap, _ = self._cap(engine, auction, owned, remaining)
        return sid, max(amount, int(share * cap))

    # ------------------------------------------------------------ price

    def _level(self, engine: Engine, sid: int, customers: list[int], available: int) -> tuple[int, int]:
        """(price to set, price the supply is planned for)."""
        g, R, t, T = self.g, engine._reservation_price, engine.tick, engine.playing_ticks
        rating = engine.store_rating[sid]
        apex = self.apex
        floor = math.ceil(engine._min_supplier_price * 1.12)
        monopoly = apex._is_monopoly(engine, sid)
        now = int(t * 500 / T)
        if g["price_mode"] == "curve":
            stage = max(s for s in STAGES if s <= now)
            target = g[f"p{stage}"] * R
        elif g["price_mode"] == "tree":
            from .tree_bot import TreeBot, _predict
            self._best(engine)
            target = _predict("price", TreeBot._look(self, engine, sid, customers)) * R
        elif g["price_mode"] == "apex":
            unit = float(engine._min_supplier_price)
            _, target = apex._choose_price(engine, sid, customers, unit, max(1, available))
        elif g["price_mode"] == "zone":
            apex._update_zone_avg(engine, sid, monopoly)
            average = apex._zone_avg_est[sid]
            target = average * (1 + g["over"]) if rating >= g["target_rating"] else average * (1 - g["under"])
        else:
            level = g["mid_price"] + g["mid_slope"] * (t / T - 0.5) + g["rating_gain"] * (rating - 4)
            target = level * R
        if g["price_mode"] in ("level", "zone", "apex"):
            if t < g["open_len"]:
                target = g["open_price"] * R
            elif T - t <= g["end_len"]:
                target = g["end_price"] * R
        target *= g["adjust_early" if now < 60 else "adjust_mid" if now < 400 else "adjust_late"]
        if rating < 3.0:
            target += g["low_rating"] * R * (3.0 - rating) / 3.0
        elif rating > 4.0:
            target += g["high_rating"] * R * (rating - 4.0)
        target += g["per_rival"] * R * min(4, self._rivals(engine, sid))
        target = int(max(floor, min(math.ceil(R) - 1, round(target))))
        demand = _willing(engine, customers, target)
        if demand > 0 and engine.store_stock[sid] > g["stock_high"] * demand:
            target = max(floor, int(round(target * (1 - g["stock_cut"]))))
        price = target
        if available <= 0:
            price = math.ceil(R)
        elif available < 0.75 * _willing(engine, customers, target):
            while price < math.ceil(R) and _willing(engine, customers, price) > available:
                price += 1
        return int(price), target

    # ------------------------------------------------------------ supply

    def _cover_supply(self, engine: Engine, sid: int, demand: int, price: int, reserved: list[int]) -> None:
        g, team, t, T = self.g, engine.teams[self.team_id], engine.tick, engine.playing_ticks
        duration = min(int(round(g["duration"])), engine.max_duration_ticks(), T - t)
        if duration < 2 or demand <= 0:
            return
        shelf = engine.map.stores[sid].shelf_capacity
        mine = [c for c in team.contracts.values() if c.store_id == sid and c.status in ("QUEUED", "ACTIVE")]
        coming = sum(c.quantity_per_tick for c in mine
                     if (c.start_tick if c.status == "ACTIVE" else c.submitted_tick + 1) < t + 2 <= c.end_tick)
        stock = engine.store_stock[sid]
        cover = g["cover"] * (g["cover_early"] if t < 0.12 * T else g["cover_late"] if t > 0.8 * T else 1.0)
        spare = max(0.0, cover - 1) * demand  # stock wanted on top of one tick of sales
        want = min(shelf, max(0.0, demand + (spare - stock) / g["refill"]))
        if coming > g["cancel_over"] * max(1.0, want) and stock > spare:
            for c in sorted(mine, key=lambda c: c.quantity_per_tick):  # drop what is not needed
                if c.status == "ACTIVE" and coming - c.quantity_per_tick >= want:
                    if engine.cancel_contract(self.team_id, c.id) is not None:
                        coming -= c.quantity_per_tick
            return
        short = int(math.ceil(want - coming))
        if short < max(4, 0.08 * demand):
            return
        for supplier in sorted(engine.map.suppliers, key=lambda s: (
                s.price_per_unit, engine.supplier_used_capacity[s.id] - s.capacity_per_tick)):
            if short <= 0:
                return
            if self._bad_suppliers.get(supplier.id, -1) >= t:
                continue
            free = supplier.capacity_per_tick - engine.supplier_used_capacity[supplier.id] - reserved[supplier.id]
            if free < 4:
                continue
            offered = supplier.price_per_unit + int(round(g["premium"]))
            if offered * duration >= price * (duration - 1):
                continue
            take = int(min(short, free, team.balance // (offered * duration)))
            d = duration
            if take < min(short, free) and duration > 5:  # short of cash: shorter, full rate
                d = 5
                take = int(min(short, free, team.balance // (offered * d)))
            if take < 4:
                return
            if engine.sign_contract(self.team_id, sid, supplier.id, take, int(offered), int(d)) is not None:
                reserved[supplier.id] += take
                short -= take

    def act_playing(self, engine: Engine) -> None:
        g, team, apex = self.g, engine.teams[self.team_id], self.apex
        if not team.owned_stores:
            return
        t, T = engine.tick, engine.playing_ticks
        apex_supply = g["supply_mode"] == "apex"
        for c in list(team.contracts.values()):
            if c.id >= 10**12:
                continue
            if c.status == "QUEUED" and t > c.submitted_tick + 1:
                if engine.cancel_contract(self.team_id, c.id) is not None:
                    self._bad_suppliers[c.supplier_id] = apex._bad_suppliers[c.supplier_id] = t + 5
            elif (c.status == "ACTIVE" and c.duration_ticks >= 10 and c.end_tick - 1 == t
                  and c.end_tick <= T - 1):
                engine.cancel_contract(self.team_id, c.id)  # replaced now, so that no tick is missed
        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]
        reserved = [0] * len(engine.map.suppliers)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick
        targets = []
        for sid in sorted(team.owned_stores):
            customers = _customers_for_rating(engine, sid)
            rating = engine.store_rating[sid]
            arriving = sum(c.quantity_per_tick for c in live
                           if c.store_id == sid and c.status == "ACTIVE" and c.start_tick is not None
                           and c.start_tick < t + 1 <= c.end_tick)
            price, target = self._level(engine, sid, customers, engine.store_stock[sid] + arriving)
            if price != engine.store_price[sid]:
                engine.set_price(self.team_id, sid, price)
            apex._prev_rating[sid], apex._prev_price[sid] = rating, price
            apex._prev_shielded[sid] = price >= engine._reservation_price
            supplied = customers if rating >= 2.0 else _customers_for_rating(engine, sid, rating_override=3.0)
            targets.append((sid, target, supplied))
        if apex_supply:
            apex._decide_supply(engine, targets, live, reserved)
        else:
            for sid, target, supplied in targets:
                self._cover_supply(engine, sid, _willing(engine, supplied, target), target, reserved)


class LearnerLive(LearnerBot):
    """The trained learner (real-field/clones/results/learner.json) for the live server, on climber's key.
    Price: ApexBot's rule, the one already proven on the real server (the learned price trees were checked
    against a game they had seen). Auction: the learned caps and the learned open bidding; a late snipe with
    these caps took no store at all in the simulator (10 of 10 games), open bidding took one every game.
    Run with --avoid-teams "Echipa 13,Sniper" so it never outbids our own bots."""

    FILE = (__import__("pathlib").Path(__file__).parents[3]
            / "openspec/changes/catalog-strategies/real-field/clones/results/learner.json")

    def __init__(self, team_id: int, **over):
        import json
        genes = json.loads(self.FILE.read_text())["genes"]
        super().__init__(team_id, genes={**genes, "price_mode": "apex", "bid_mode": "open"}, **over)
        self.rival_names: dict[int, str] = {}

    OWN = ("Echipa 13", "Echipa 14", "Sniper")

    def decide_auction(self, engine):
        """Open bidding must never raise against our own bots (winner, Sniper)."""
        self.avoid_teams |= {i for i, n in self.rival_names.items() if n in self.OWN and i != self.team_id}
        return super().decide_auction(engine)


from bot.training.simulator.rival_styles import STYLES  # noqa: E402

STYLES["learner"] = LearnerLive
STYLES["climber"] = LearnerLive  # climber's key plays the learner (Kayus, 2026-12-06)
