"""Bots built from the practice-server logs (openspec/changes/catalog-strategies/real-field/).

What the logs showed and these bots do:
- rivals sold below our bots (about half the reservation price early), so our ratings fell even with
  full shelves. The price follows the zone average read back from how our own rating moves, stays a
  little under it while the rating climbs, and goes above it once the rating is near the ceiling;
- orders shrank by the leftover stock and stayed small for a whole contract, with a gap at every
  renewal. Supply keeps a rate: committed units per tick follow demand, renewals overlap, no cancels;
- winners owned a two-zone store worth about 240+ and a second one bought late and cheap (Winner only).

Imported at the bottom of rival_styles; adds its bots to STYLES.
"""
from __future__ import annotations

import math

from bot.training.simulator.engine import Engine
from bot.training.simulator.rival_styles import (STYLES, BargainHunterT500, CatalogBot, QueueJumperT500, RivalReader,
                                                 _best_price, _customers, _willing)


class Climber(CatalogBot):
    """Rating-climbing price and steady supply; bids like the champion."""

    CFG = dict(CatalogBot.CFG,
               start_price=0.52,   # first guess of the zone average, as a share of the reservation price
               under=0.04,         # price below the zone average while the rating climbs
               over=0.06,          # price above it once the rating is at the target
               target_rating=4.8,
               window=8,           # ticks of rating history behind one reading of the zone average
               supply=1.0,         # committed units per tick as a share of demand (not "buffer": live_v6 raises
                                   # that one to 1.15, which cost about a tenth of the net worth here)
               cushion=0.6,        # ticks of demand that may stay on the shelf before orders shrink
               harvest=0.08,       # last share of the game: stop paying for rating
               premium=0, headroom=0.0, cycle=False)

    def __init__(self, team_id: int, **over):
        super().__init__(team_id, **over)
        self._history: dict[int, list] = {}  # store -> [(tick, rating, price, fully served)]
        self._average: dict[int, float] = {}

    # ------------------------------------------------------------ price

    def _contested(self, engine: Engine, sid: int) -> bool:
        return any(engine.store_owner[s] not in (-1, self.team_id)
                   for z in engine.map.stores[sid].zone_ids for s in engine.map.zones[z].store_ids)

    def _read_average(self, engine: Engine, sid: int) -> float:
        """Zone average price, from the server's rating rule applied to our own rating changes."""
        rules, R = engine.rules, engine._reservation_price
        estimate = self._average.get(sid, self.cfg["start_price"] * R)
        history = self._history.get(sid, [])
        served = history[-int(self.cfg["window"]):]
        if len(served) >= 3 and all(h[3] for h in served) and served[-1][0] > served[0][0]:
            first, last = served[0], served[-1]
            if all(rules.min_rating + 0.05 < r < rules.max_rating - 0.05 for r in (first[1], last[1])):
                slope = (last[1] - first[1]) / (last[0] - first[0])
                fulfilled = (1 - rules.fulfillment_target) * rules.fulfillment_reward_scale
                factor = 1 - (slope - fulfilled) / rules.rating_delta_scale
                if factor > 0.2:
                    price = sum(h[2] for h in served[:-1]) / (len(served) - 1)
                    seen = min(0.8 * R, max(0.36 * R, price / factor))
                    estimate = 0.7 * estimate + 0.3 * seen
        self._average[sid] = estimate
        return estimate

    def _price(self, engine: Engine, sid: int, customers: list[int]) -> int:
        cfg = self.cfg
        cost = engine._min_supplier_price
        best = _best_price(engine, customers, cost, engine.map.stores[sid].shelf_capacity)
        if not self._contested(engine, sid):
            return best
        average = self._read_average(engine, sid)
        harvesting = engine.tick >= (1 - cfg["harvest"]) * engine.playing_ticks
        if engine.store_rating[sid] >= cfg["target_rating"] or harvesting:
            price = min(best, average * (1 + cfg["over"]))
        else:
            price = min(best, average * (1 - cfg["under"]))
        return max(math.ceil(cost * 1.15), round(price))

    # ------------------------------------------------------------ playing

    def act_playing(self, engine: Engine) -> None:
        cfg, team = self.cfg, engine.teams[self.team_id]
        t, ticks = engine.tick, engine.playing_ticks
        R = engine._reservation_price
        for c in self._live(engine):
            if c.status == "QUEUED" and t > c.submitted_tick + 1:
                engine.cancel_contract(self.team_id, c.id)
                self._bad_suppliers[c.supplier_id] = t + 5
        live = self._live(engine)
        reserved = [0] * len(engine.map.suppliers)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick

        for sid in sorted(team.owned_stores):
            customers = _customers(engine, self.team_id, sid)
            stock = engine.store_stock[sid]
            arriving = sum(c.quantity_per_tick for c in live
                           if c.store_id == sid and c.status == "ACTIVE" and c.start_tick is not None
                           and c.start_tick < t + 1 <= c.end_tick)
            if cfg["endgame"] and t >= ticks - 1:
                price = _best_price(engine, customers, engine._min_supplier_price, max(1, stock + arriving))
                engine.set_price(self.team_id, sid, max(1, price))
                continue
            normal = self._price(engine, sid, customers)
            demand = _willing(engine, customers, normal)
            price = normal
            available = stock + arriving
            if cfg["shield"]:
                if available <= 0:
                    price = math.ceil(R)
                elif available < demand:
                    while price < R and _willing(engine, customers, price) > available:
                        price += 1
            history = self._history.setdefault(sid, [])
            if not history or history[-1][0] < t:
                served = available >= _willing(engine, customers, price) and price < R
                history.append((t, engine.store_rating[sid], price, served))
                del history[:-32]
            if price != engine.store_price[sid]:
                engine.set_price(self.team_id, sid, int(price))
            self._steady_supply(engine, sid, demand, normal, reserved)

    def _steady_supply(self, engine: Engine, sid: int, demand: int, price: int, reserved: list[int]) -> None:
        cfg, team = self.cfg, engine.teams[self.team_id]
        t, ticks = engine.tick, engine.playing_ticks
        longest = engine.max_duration_ticks()
        duration = min(longest, ticks - t)  # delivers from t + 2 to t + duration
        if duration < 2 or demand <= 0:
            return
        shelf = engine.map.stores[sid].shelf_capacity
        need = min(shelf, math.ceil(demand * cfg["supply"]))
        spare = max(0, engine.store_stock[sid] - cfg["cushion"] * need)
        need -= int(spare / 10)
        mine = [c for c in self._live(engine) if c.store_id == sid]

        def committed(tick: int) -> int:
            return sum(c.quantity_per_tick for c in mine
                       if (c.start_tick if c.status == "ACTIVE" else c.submitted_tick + 1) < tick <= c.end_tick)

        # long contracts also cover t + 3, so a late server response leaves no gap at a renewal;
        # in short games that one tick of overlap would cost too much
        last = min(t + 3 if longest >= 30 else t + 2, t + duration)
        short = need - min(committed(k) for k in range(t + 2, last + 1))
        if short < max(4, 0.08 * need):
            return
        cheapest_first = sorted(engine.map.suppliers, key=lambda s: (
            s.price_per_unit, engine.supplier_used_capacity[s.id] - s.capacity_per_tick))
        for supplier in cheapest_first:
            if short <= 0:
                return
            if self._bad_suppliers.get(supplier.id, -1) >= t:
                continue
            free = supplier.capacity_per_tick - engine.supplier_used_capacity[supplier.id] - reserved[supplier.id]
            if free < 4:
                continue
            offered = supplier.price_per_unit + int(cfg["premium"])
            useful = duration - 1
            if offered * duration >= price * useful:
                continue
            take = min(short, free)
            d = duration
            if offered * take * d > team.balance:  # short of cash: a shorter contract at the full rate
                d = team.balance // (offered * take)
                if d < 5:
                    d = min(5, duration)
                    take = team.balance // (offered * d)
                if take < 4 or d < 2 or offered * d >= price * (d - 1):
                    return
            if engine.sign_contract(self.team_id, sid, supplier.id, int(take), int(offered), int(d)) is not None:
                reserved[supplier.id] += take
                short -= take


class Winner(Climber):
    """Climber that buys like the top teams: a two-zone anchor first, a second store late and cheap."""

    CFG = dict(Climber.CFG,
               anchor_top=0.25,    # a first store worth waiting for: this top share of the map's stores
               anchor_frac=0.75,   # most paid for it, as a share of the starting cash
               second_frac=0.45,   # second store worth anchor_value or more
               late_rounds=30,     # stores left when the second store is bought in earnest
               timing="snipe")
    # search on the realistic-auction test (tuned/winner_500.json): net worth 1.89 M -> 2.11 M there
    CFG.update(
               start_price=0.5127,
               under=0.0614,
               over=0.0558,
               target_rating=4.5828,
               harvest=0.1121,
               supply=0.9821,
               cushion=0.5404,
               premium=0,
               headroom=0.0332,
               shade=0.7402,
               patience=1.2353,
               secure_frac=0.6788,
               reserve_frac=0.0655,
               max_bid_frac=0.9503,
               step_frac=0.2578,
               cheap_frac=0.0205,
               anchor_top=0.2006,
               anchor_frac=0.7374,
               second_frac=0.3535,
               late_rounds=33,
               good_frac=0.89,    # most paid for a good first store
               elite_share=0.9,   # a store this close to the best one of the map is a winner for sure
               elite_frac=0.95,   # and worth almost all the cash: a cheap second one is found later
               open_share=1.0,    # the one late bid on it is the whole cap
               second_open=0.5,   # same, in the last rounds (second store, or still without one)
               live_snipe_ms=700)  # real snipers win with 0.2-0.6 s left; our send takes 0.05-0.2 s

    def configure_open_bidding(self, no_snipe: bool, avoid_teams=()) -> None:
        """Called by the live client only. Winner always bids at the end of the round: --no-snipe is
        ignored. The live client looks every 0.2 s; the simulators step 1 s, hence the wider default."""
        self.avoid_teams = set(avoid_teams)
        self.cfg["snipe_ms"] = self.cfg["live_snipe_ms"]

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        sid, amount = super().decide_auction(engine)
        auction = engine.round_for_store(sid)
        if amount is None or auction is None:
            return sid, amount
        # one late bid has to count: a small step over the high bid loses to the other late bidders
        owned = set(engine.teams[self.team_id].owned_stores)
        remaining = {s for z in engine.map.zones for s in z.store_ids} - {
            r.store_id for r in engine.auction_rounds.values()}
        if not owned and self._worth(engine, sid) >= self._good(engine):
            share = self.cfg["open_share"]
        elif sum(engine.store_owner[s] == -1 for s in remaining) <= 3:
            share = self.cfg["second_open"]
        else:
            return sid, amount
        cap, _ = self._cap(engine, auction, owned, remaining)
        return sid, max(amount, int(share * cap))

    def _good(self, engine: Engine) -> float:
        values = sorted((self._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
        return values[int(self.cfg["anchor_top"] * (len(values) - 1))]

    @staticmethod
    def _worth(engine: Engine, sid: int) -> float:
        return sum(engine.map.zones[z].population / len(engine.map.zones[z].store_ids)
                   for z in engine.map.stores[sid].zone_ids)

    def _cap(self, engine: Engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        cfg, team = self.cfg, engine.teams[self.team_id]
        sid, start = auction.store_id, engine.starting_balance
        worth = self._worth(engine, sid)
        values = sorted((self._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
        good = values[int(cfg["anchor_top"] * (len(values) - 1))]
        # joining in the middle of the auction: stores sold before we arrived are not still to come
        remaining = {s for s in remaining if engine.store_owner[s] == -1}
        if not owned:
            storeless = sum(not t.owned_stores for t in engine.teams.values())
            if len(remaining) <= 3 or len(remaining) < storeless:  # without a store there is no rank
                return int(min(team.balance, 0.9 * start)), True
            better = sum(self._worth(engine, s) >= good for s in remaining)
            if worth >= good:
                # never more than 93% of the cash: the rest pays for the first stock
                frac = cfg["good_frac"]  # real games: good stores went for 74k-92k of 100k
                if worth >= cfg["elite_share"] * values[0]:
                    frac = cfg["elite_frac"]
            elif better == 0 or len(remaining) <= max(10, 1.2 * storeless):
                frac = cfg["anchor_frac"] * min(1.0, worth / good)
            else:
                frac = 0.0  # no cheap weak first store: it fills a slot the good ones need
            return int(min(team.balance, frac * start)), False
        # `remaining` does not hold the store on sale: with nobody storeless, the last one is open to us
        if len(remaining) < sum(not t.owned_stores for t in engine.teams.values()):
            return 0, False  # leave the last stores to teams that have none
        last = len(remaining) <= 3  # last chance for a second store: take any
        zones = set(engine.map.stores[sid].zone_ids)
        overlap = any(zones & set(engine.map.stores[s].zone_ids) for s in owned)
        if overlap and not last:
            return 0, False  # two of ours in one zone split the same customers
        if last:
            frac = cfg["second_frac"] * (0.5 if overlap else 1.0)
        elif len(remaining) > cfg["late_rounds"]:
            frac = 0.03
        elif worth >= good:
            frac = cfg["second_frac"]
        elif worth >= 0.6 * good:
            frac = 0.6 * cfg["second_frac"]
        else:
            frac = 0.4 * cfg["second_frac"]
        # after an expensive first store the reserve would leave nothing: still offer half of what is left
        spare = max(team.balance - cfg["reserve_frac"] * start, 0.5 * team.balance)
        return int(min(frac * start, spare)), False


class RivalReaderLive(Climber):
    """rival_reader's bidding with the Climber's price and supply."""

    CFG = dict(Climber.CFG, secure_frac=RivalReader.CFG["secure_frac"], jump_when_securing=False)


def _bids_like(parent) -> dict:
    """The auction settings of an existing bot (the ones tuned at 500 ticks)."""
    keys = ("shade", "patience", "secure_frac", "reserve_frac", "max_bid_frac", "step_frac", "cheap_frac")
    return {k: parent.CFG[k] for k in keys if k in parent.CFG}


class QueueJumperLive(Climber):
    """queue_jumper_t500's bidding with the Climber's price and supply."""

    CFG = dict(Climber.CFG, **_bids_like(QueueJumperT500))


class BargainHunterLive(Climber):
    """bargain_hunter_t500's bidding with the Climber's price and supply."""

    CFG = dict(Climber.CFG, **_bids_like(BargainHunterT500))


LIVE_STYLES = {
    "climber": Climber,
    "winner": Winner,
    "rival_reader_live": RivalReaderLive,
    "queue_jumper_live": QueueJumperLive,
    "bargain_hunter_live": BargainHunterLive,
}
STYLES.update(LIVE_STYLES)
