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

import json
import math
from pathlib import Path

from bot.training.simulator.engine import AUCTION, Engine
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
               shield_empty=True,  # price at R on an empty shelf
               lift_step=0.0,      # in-game price search: change per tick (0: off)
               lift_band=0.2,      # rating this far under the target pulls the price back down
               lift_max=1.0,       # highest multiplier over the read zone average
               premium=0, headroom=0.0, cycle=False)

    def __init__(self, team_id: int, **over):
        super().__init__(team_id, **over)
        self._history: dict[int, list] = {}  # store -> [(tick, rating, price, fully served)]
        self._average: dict[int, float] = {}
        self._lift: dict[int, float] = {}       # store -> price multiplier learned during the game
        self._lift_tick: dict[int, int] = {}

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

    def _lift_for(self, engine: Engine, sid: int) -> float:
        """Read every tick: while the rating holds at the target and every customer was served, the
        price creeps up; once the rating falls clearly below the target it comes back down. So the price
        finds, during the game, the highest level the rating can carry (a rating stuck at the maximum
        is margin given away)."""
        cfg = self.cfg
        lift = self._lift.get(sid, 1.0)
        if not cfg["lift_step"] or self._lift_tick.get(sid) == engine.tick:
            return lift
        self._lift_tick[sid] = engine.tick
        history = self._history.get(sid, [])
        served = not history or history[-1][3]
        rating = engine.store_rating[sid]
        if rating >= cfg["target_rating"] and served:
            lift *= 1 + cfg["lift_step"]
        elif rating < cfg["target_rating"] - cfg["lift_band"]:
            lift *= 1 - cfg["lift_step"]
        lift = min(cfg["lift_max"], max(1.0, lift))
        self._lift[sid] = lift
        return lift

    def _price(self, engine: Engine, sid: int, customers: list[int]) -> int:
        cfg = self.cfg
        cost = engine._min_supplier_price
        best = _best_price(engine, customers, cost, engine.map.stores[sid].shelf_capacity)
        if not self._contested(engine, sid):
            return best
        average = self._read_average(engine, sid) * self._lift_for(engine, sid)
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
                    # an empty shelf sells nothing at any price; on the real server a price far over the zone
                    # average costs ~0.05 rating per tick on top (game 03:19 UTC: 52-62 for 12 ticks, -0.28)
                    price = math.ceil(R) if cfg["shield_empty"] else normal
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
    CFG.update(first_max=1.0, keep=0)  # 72k/10k lost every good store at 04:14 UTC (they sold for 77-95k): off
    CFG.update(
               start_price=0.5127,  # 0.60 started over the zone average: rating slope 0.0006/tick at t25-100
               under=0.0614,      # back: with under=0 the real rating climbed at 0.0036/tick, 0.005-0.0064 before
               shield_empty=False,
               shield=False,      # real games: short stock pushed the price to 46-61 and the rating 3.0 -> 2.06 in 40 ticks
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
               elite_frac=0.925,  # real games: 95k never paid off; 92.5k still beats the fixed 90k and 92k bidders
               open_share=1.0,    # the one late bid on it is the whole cap
               second_open=0.5,   # same, in the last rounds (second store, or still without one)
               live_window_ms=1500,  # live: start answering this long before the end
               live_step=1500,       # raise over the leader, not the whole cap
               live_last_ms=350,     # the last answer: real snipers win with 0.2-0.6 s left, we send in 0.05-0.15 s
               live_last_step=1500,  # the last answer's raise
               top_n=3,           # the best stores of the map by population share: bid elite_frac on them
               wait_ratio=1.5,    # skip a first store while one this much better (and in the top) is to come
               twin_share=0.85,   # a store still to come worth this share of the one on sale is its twin
               twin_frac=0.925,   # top store with a twin to come: beats the fixed 90k-92k bidders, not a war
               alike_share=0.9,   # a store at least this share of the one on sale is a substitute
               alike_min=5,       # with this many substitutes still to come, a non-top first store
               alike_frac=0.65,   # is worth at most this share of the cash
               weak_second=0.6,   # second store under this share of a good store's worth: only in the last
               weak_wait=10,      # this many rounds (better ones still go cheap later)
               own_teams=("Echipa 13", "Echipa 14", "Sniper"),  # our bots on the server: winner, climber, apex
               profile_games=3,   # trust a team's recorded top bid after this many real games
               profile_margin=0.03,  # over a recorded top bid that was not a fixed amount
               lift_step=0.005,   # in-game price search on (sim +0.5%; real games: rating stuck at 5.0 = margin given away)
               lift_max=1.3)

    live_auction = False  # set by the live client; the simulators keep the old behaviour

    def configure_open_bidding(self, no_snipe: bool, avoid_teams=()) -> None:
        """Called by the live client only. Winner always bids at the end of the round, in small steps:
        --no-snipe is ignored."""
        self.avoid_teams = set(avoid_teams)
        if "live_snipe_ms" in self.cfg:  # subclasses with one late bid of their own (Diana)
            self.cfg["snipe_ms"] = self.cfg["live_snipe_ms"]
            return
        self.live_auction = True
        self.cfg["snipe_ms"] = self.cfg["live_window_ms"]
        self._looked: set = set()  # (round, stage, high bid) already decided on

    # LiveV6Bot hands these two to a bot with live_auction set: it has to be asked several times a round.

    def wake_in(self, engine: Engine) -> float:
        return 0.03 if self.live_auction and engine.phase == AUCTION and engine.open_rounds else 0.2

    def auction_due(self, engine: Engine) -> bool:
        last = engine._last_bid_attempt.get(self.team_id)  # noqa: SLF001
        if last is not None and engine.now_ms - last < engine.rules.auction_bid_cooldown_ms:
            return False
        if not self.live_auction:
            return True
        due = False
        for r in engine.open_rounds:
            stage = self._stage(engine, r)
            if stage is None or (r.high_bid and r.high_bid.team_id == self.team_id):
                continue
            key = (r.id, stage, r.high_bid.amount if r.high_bid else 0)
            if key not in self._looked:  # once per state: the loop spins and logs every decision
                self._looked.add(key)
                due = True
        return due

    def _stage(self, engine: Engine, r) -> str | None:
        """"step" or "last" when a bid may go out now. Between them nothing is sent, so that the
        500 ms cooldown is over when the last answer is due."""
        cfg, left = self.cfg, r.ends_at_ms - engine.now_ms
        if left <= 0 or left > cfg["live_window_ms"]:
            return None
        if left <= cfg["live_last_ms"]:
            return "last"
        free_again = cfg["live_last_ms"] + engine.rules.auction_bid_cooldown_ms + 20
        return "step" if left >= free_again else None

    def _live_bid(self, engine: Engine) -> tuple[int, int | None]:
        cfg, team = self.cfg, engine.teams[self.team_id]
        rounds = engine.open_rounds
        if not rounds:
            return 0, None
        owned = set(team.owned_stores)
        last = engine._last_bid_attempt.get(self.team_id)  # noqa: SLF001
        if len(owned) >= min(cfg["max_stores"], engine.max_stores_per_team) or (
                last is not None and engine.now_ms - last < engine.rules.auction_bid_cooldown_ms):
            return rounds[0].store_id, None
        remaining = {s for z in engine.map.zones for s in z.store_ids} - {
            r.store_id for r in engine.auction_rounds.values()}
        for auction in rounds:
            high, stage = auction.high_bid, self._stage(engine, auction)
            if stage is None or (high and (high.team_id == self.team_id or high.team_id in self.avoid_teams)):
                continue
            current = high.amount if high else 0
            cap, secure = self._cap(engine, auction, owned, remaining)
            minimum = max(engine.rules.auction_min_bid, current + 1)
            if cap < minimum:
                continue
            step = cfg["live_last_step" if stage == "last" else "live_step"]
            # the last stores while we have none: all of it, without a store there is no rank.
            # The last answer on a top store is the whole cap: a sniper after it (0.2 s, fixed 90k/92k)
            # cannot be answered any more, so leader + step would lose to anyone between the two.
            top_last = stage == "last" and not owned and self._is_top(engine, auction.store_id)
            if secure:
                amount = cap
            elif top_last:
                # just over the most any rival that can still buy may send after us (its cash, or the most it
                # ever bid on the real server), never over the cap
                amount = min(cap, max(minimum, current + step, self._threat(engine) + 1))
            else:
                amount = max(minimum, min(cap, current + step))
            return auction.store_id, int(amount)
        return rounds[0].store_id, None

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        if self.live_auction:
            return self._live_bid(engine)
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

    def _threat(self, engine: Engine) -> int:
        """Highest bid a rival may still send in this round: its cash, capped by the most it ever bid in
        the recorded real games (exactly, for teams with a fixed bid; +3% otherwise). Teams with few games
        on record or unknown names count with all their cash."""
        cfg, names, profiles = self.cfg, getattr(self, "rival_names", None) or {}, _team_profiles()
        top = 0
        for tid, team in engine.teams.items():
            if tid == self.team_id or len(team.owned_stores) >= engine.max_stores_per_team:
                continue
            if tid in getattr(self, "avoid_teams", ()) or names.get(tid) in cfg["own_teams"]:
                continue  # our own other bots do not snipe us
            limit = team.balance
            known = profiles.get(names.get(tid))
            if known and known["games"] >= cfg["profile_games"]:
                limit = min(limit, known["max_bid"] if known["fixed"] else known["max_bid"] * (1 + cfg["profile_margin"]))
            top = max(top, int(limit))
        return top

    def _is_top(self, engine: Engine, sid: int) -> bool:
        if not self.cfg["top_n"]:
            return False
        values = sorted((self._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
        return self._worth(engine, sid) >= values[min(self.cfg["top_n"], len(values)) - 1]

    def _good(self, engine: Engine) -> float:
        values = sorted((self._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
        return values[int(self.cfg["anchor_top"] * (len(values) - 1))]

    @staticmethod
    def _worth(engine: Engine, sid: int) -> float:
        return sum(engine.map.zones[z].population / len(engine.map.zones[z].store_ids)
                   for z in engine.map.stores[sid].zone_ids)

    def _cap(self, engine: Engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        """Sniper's money rules on top (game of 03:43 UTC: 92.5k for a crowded store and 4k left put winner
        13th; Sniper paid at most 72k + 54k, kept 10k and ended 3rd): first store at most first_max of the
        starting cash, always keep `keep` unless it is the last chance."""
        cap, secure = self._cap_steps(engine, auction, owned, remaining)
        balance, start = engine.teams[self.team_id].balance, engine.starting_balance
        if not owned:
            cap = min(cap, int(self.cfg["first_max"] * start))
        keep = 5_000 if secure else self.cfg["keep"]
        return max(0, min(cap, balance - keep)), secure

    def _cap_steps(self, engine: Engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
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
            top = values[min(cfg["top_n"], len(values)) - 1] if cfg["top_n"] else float("inf")
            waiting = [s for s in remaining if self._worth(engine, s) >= max(top, cfg["wait_ratio"] * worth)]
            if waiting:
                frac = 0.0  # a far better store is still to come (even after a top-3 one): keep the cash for it
            elif worth >= top:
                # one of the best few of the map: what the top teams fight for. While one almost as good
                # is still to come, a bidding war on this one is left to the others at twin_frac.
                twin = any(self._worth(engine, s) >= cfg["twin_share"] * worth for s in remaining if s != sid)
                frac = cfg["twin_frac"] if twin else cfg["elite_frac"]
            elif worth >= good:
                # never more than 93% of the cash: the rest pays for the first stock
                frac = cfg["good_frac"]  # real games: good stores went for 74k-92k of 100k
                if worth >= cfg["elite_share"] * values[0]:
                    frac = cfg["elite_frac"]
                # Many stores almost as good still to come (flat map): some of them go cheap. Game 03:19 UTC:
                # we paid 86.8k for value 264 while Echipa 14 got 240 for 62k and κ 244 for 9.4k.
                alike = sum(self._worth(engine, s) >= cfg["alike_share"] * worth for s in remaining)
                if alike >= cfg["alike_min"]:
                    frac = min(frac, cfg["alike_frac"])
            elif better == 0 or len(remaining) <= max(10, 1.2 * storeless):
                frac = cfg["anchor_frac"] * min(1.0, worth / good)
            else:
                frac = 0.0  # no cheap weak first store: it fills a slot the good ones need
            return int(min(team.balance, frac * start)), False
        # `remaining` does not hold the store on sale: with nobody storeless, the last one is open to us
        if len(remaining) < sum(not t.owned_stores for t in engine.teams.values()):
            return 0, False  # leave the last stores to teams that have none
        last = len(remaining) <= 3  # last chance for a second store: take any
        # A weak second store fills the slot early; in real games 2-zone stores still went for 2-650
        # in the second half of the auction (game 03:19 UTC: Outpost 10, value 93, at 1,500 in round 7;
        # Outpost 07, value 200, sold for 50 in round 21). A shared zone is no reason to skip: customers
        # split by rating, so a second store of ours in the zone takes from the rivals, not from ours.
        storeless = sum(not t.owned_stores for t in engine.teams.values())  # they get the last stores
        if not last and worth < cfg["weak_second"] * good and len(remaining) > cfg["weak_wait"] + storeless:
            return 0, False
        if last:
            frac = cfg["second_frac"]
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


_PROFILES: dict | None = None


def _team_profiles() -> dict:
    """team name -> {games, max_bid, fixed}, from team_profiles.json next to this file ({} if missing)."""
    global _PROFILES
    if _PROFILES is None:
        try:
            _PROFILES = json.loads(Path(__file__).with_name("team_profiles.json").read_text())["teams"]
        except (OSError, ValueError, KeyError):
            _PROFILES = {}
    return _PROFILES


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


class Diana(Winner):
    """Diana-inspired strategy distilled from games 12, 13, 17, 20:
    snipes elite 2-zone stores up to ~88k (or takes one cheap <= 9k 1-zone backup and saves ~91k
    for an elite 2nd), preserves >= 12k early working cash, and pairs ApexBot's adaptive
    zone-average pricing + carry-exact multi-store supply with Diana's aggressive rating-climb floor."""

    CFG = dict(Winner.CFG,
               anchor_top=0.20,
               cheap_first_frac=0.09,
               reserve_cash=12_000,
               elite_frac=0.88,
               good_frac=0.85,
               second_open=0.5,
               apex_buffer=1.12,
               live_snipe_ms=650)

    def __init__(self, team_id: int, **over):
        super().__init__(team_id, **over)
        from .apex_bot import ApexBot
        self._apex = ApexBot(team_id, buffer=self.cfg["apex_buffer"])

    def _cap(self, engine: Engine, auction, owned: set[int], remaining: set[int]) -> tuple[int, bool]:
        cfg, team = self.cfg, engine.teams[self.team_id]
        sid, start = auction.store_id, engine.starting_balance
        worth = self._worth(engine, sid)
        values = sorted((self._worth(engine, s.id) for s in engine.map.stores if s.zone_ids), reverse=True)
        good = values[int(cfg["anchor_top"] * (len(values) - 1))]
        remaining = {s for s in remaining if engine.store_owner[s] == -1}
        storeless = sum(not t.owned_stores for t in engine.teams.values())
        last = len(remaining) <= 3

        if not owned:
            if last or len(remaining) < storeless:
                return int(min(team.balance, 0.90 * start)), True
            reserve = min(cfg["reserve_cash"], int(0.12 * start))
            if worth >= good:
                frac = cfg["elite_frac"] if worth >= 0.90 * values[0] else cfg["good_frac"]
                return int(min(max(0, team.balance - reserve), frac * start)), False
            better = sum(self._worth(engine, s) >= good for s in remaining)
            if better == 0 or len(remaining) <= max(10, int(1.2 * storeless)):
                frac = 0.75 * min(1.0, worth / good)
                return int(min(max(0, team.balance - reserve), frac * start)), False
            if worth >= 0.35 * values[0]:
                # Cheap 1-zone backup while keeping ~91% cash for an elite 2-zone second store.
                keep = int((1.0 - cfg["cheap_first_frac"]) * start)
                return int(min(max(0, team.balance - keep), cfg["cheap_first_frac"] * start)), False
            return 0, False

        if len(remaining) < storeless:
            return 0, False
        zones = set(engine.map.stores[sid].zone_ids)
        owned_zones = {z for s in owned for z in engine.map.stores[s].zone_ids}
        overlap = bool(zones & owned_zones)
        if overlap and not last:
            return 0, False

        first_good = max(self._worth(engine, s) for s in owned) >= good
        if first_good:
            if last:
                frac = 0.35 * (0.5 if overlap else 1.0)
            elif len(remaining) > 25:
                frac = 0.05
            elif worth >= good:
                frac = 0.22
            elif worth >= 0.6 * good:
                frac = 0.12
            else:
                frac = 0.07
        else:
            if worth >= good:
                frac = cfg["good_frac"]
            elif last:
                frac = 0.45 * (0.5 if overlap else 1.0)
            else:
                better_left = sum(
                    self._worth(engine, s) >= good and not (set(engine.map.stores[s].zone_ids) & owned_zones)
                    for s in remaining
                )
                if better_left == 0 or len(remaining) <= 10:
                    frac = 0.50 * min(1.0, worth / good)
                else:
                    return 0, False

        reserve = min(cfg["reserve_cash"], int(0.12 * start)) if not last else int(0.08 * start)
        spare = max(0, team.balance - reserve)
        if last:
            spare = max(spare, int(0.5 * team.balance))
        return int(min(frac * start, spare)), False

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        sid, amount = CatalogBot.decide_auction(self, engine)
        auction = engine.round_for_store(sid)
        if amount is None or auction is None or self.cfg["timing"] != "snipe":
            return sid, amount
        owned = set(engine.teams[self.team_id].owned_stores)
        remaining = {s for z in engine.map.zones for s in z.store_ids} - {
            r.store_id for r in engine.auction_rounds.values()}
        rem_open = sum(engine.store_owner[s] == -1 for s in remaining)
        if self._worth(engine, sid) >= self._good(engine):
            share = 1.0
        elif rem_open <= 3:
            share = 1.0 if not owned else self.cfg["second_open"]
        else:
            return sid, amount
        cap, _ = self._cap(engine, auction, owned, remaining)
        return sid, max(amount, int(share * cap))

    def act_playing(self, engine: Engine) -> None:
        from .apex_bot import _customers_for_rating, _willing as apex_willing
        team, apex = engine.teams[self.team_id], self._apex
        if not team.owned_stores:
            return
        t, T, R = engine.tick, engine.playing_ticks, engine._reservation_price
        for c in list(team.contracts.values()):
            if c.status == "QUEUED" and t > c.submitted_tick + 1:
                if engine.cancel_contract(self.team_id, c.id) is not None:
                    apex._bad_suppliers[c.supplier_id] = t + 5
            elif (c.status == "ACTIVE" and c.duration_ticks >= 10 and c.end_tick - 1 == t
                  and c.end_tick <= T - 1):
                engine.cancel_contract(self.team_id, c.id)
        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]
        reserved = [0] * len(engine.map.suppliers)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick

        tiers = sorted({s.price_per_unit for s in engine.map.suppliers})
        est_unit = float(apex._offered_price(engine, min(engine.map.suppliers, key=lambda s: s.price_per_unit),
                                             reserved, tiers))
        targets = []
        for sid in sorted(team.owned_stores):
            customers = _customers_for_rating(engine, sid)
            rating = engine.store_rating[sid]
            arriving = sum(c.quantity_per_tick for c in live
                           if c.store_id == sid and c.status == "ACTIVE" and c.start_tick is not None
                           and c.start_tick < t + 1 <= c.end_tick)
            available = engine.store_stock[sid] + arriving
            price, base_target = apex._choose_price(engine, sid, customers, est_unit, available)
            # Diana rating-climb boost: when rating is still below 3.6 in a contested zone, allow matching
            # low-pricing rivals down to 0.44R so rating climbs without sacrificing late-game margin.
            if (rating < 3.6 and T - t > 120 and not apex._is_monopoly(engine, sid)
                    and apex._zone_avg_est.get(sid, R) < 0.54 * R):
                low_floor = max(math.ceil(engine._min_supplier_price * 1.15), round(0.44 * R))
                alt = max(low_floor, int(math.floor(apex._zone_avg_est[sid] - 1)))
                if alt < base_target:
                    base_target = alt
                    if available <= 0:
                        price = math.ceil(R)
                    elif available < 0.75 * apex_willing(engine, customers, base_target):
                        p = base_target
                        while p < math.ceil(R) and apex_willing(engine, customers, p) > available:
                            p += 1
                        price = p
                    else:
                        price = base_target
            if price != engine.store_price[sid]:
                engine.set_price(self.team_id, sid, int(price))
            apex._prev_rating[sid], apex._prev_price[sid] = rating, int(price)
            apex._prev_shielded[sid] = price >= R
            supplied = customers if rating >= 2.3 else _customers_for_rating(engine, sid, rating_override=3.0)
            targets.append((sid, base_target, supplied))
        apex._decide_supply(engine, targets, live, reserved)


LIVE_STYLES = {
    "climber": Climber,
    "winner": Winner,
    "winner_lean": Winner,  # the lean money rules are now winner itself
    "diana": Diana,
    "rival_reader_live": RivalReaderLive,
    "queue_jumper_live": QueueJumperLive,
    "bargain_hunter_live": BargainHunterLive,
}
STYLES.update(LIVE_STYLES)

# counter_bot subclasses Winner; when this module is imported before rival_styles it is loaded here.
from bot.training.simulator import counter_bot  # noqa: E402,F401

# Climber's key plays the old climber again: at 04:14 UTC the learner paid 87.9k for a 1-zone store.
STYLES["climber_old"] = Climber
try:
    from bot.training.simulator.learner_bot import LearnerLive  # noqa: E402
    STYLES["learner"] = LearnerLive
except ImportError:  # learner_bot is being imported first: it sets STYLES["climber"] itself at its end
    pass
