"""Strategy plug-ins. Add a new one in 3 steps:

  1. subclass harness.Strategy (hooks: setup, auction_step, on_bid_result,
     on_playing_start, on_tick) — reuse common.Bidder / Valuer / Operator;
  2. add a factory to REGISTRY below: name -> lambda: MyStrategy(**params);
  3. reference the name in a field (run_tournament.py --field / FIELDS).

Strategies must only use the Ctx API (public info + own team).
"""
from __future__ import annotations

from typing import Optional

from .common import (Bidder, Operator, Valuer, best_price, cheapest_cost, customers_by_zone,
                     price_competitive, price_fixed, price_profit)
from .harness import AuctionSnapshot, Ctx, Strategy


# ======================================================================
# (a) Naive playbot clones (SpiceRush/playbot/internal/strategy/naive.go)
# ======================================================================
class NaiveGo(Strategy):
    """Faithful clone of the Go reference bot, including its quirks:
      * reacts only to auction broadcasts that changed;
      * `balance_bug=True`: its balance comes from `tick` leaderboard events,
        which during AUCTION still say 0 -> it bids high+1 (observed in
        scripts/.run logs: stores bought for 1);
      * after ONE accepted bid it never bids again (pendingBids never
        decremented) -> if outbid it ends DNQ;
      * one live contract at a time (all suppliers are the same category),
        suppliers tried in id order at list price; contract_dur > cap -> 400
        for every supplier -> never stocks, never prices (default flags!);
      * price set once = int(supplier price * margin).
    """
    name = "naive"

    def __init__(self, bid_mult=0.3, margin=1.2, qty=10, dur=20, max_contracts=3, balance_bug=True):
        self.bid_mult, self.margin, self.qty, self.dur = bid_mult, margin, qty, dur
        self.max_contracts = max_contracts
        self.balance_bug = balance_bug
        self.pending = 0
        self.bid_rounds: set[int] = set()
        self.last_version = -1
        self.priced: set[int] = set()

    def auction_step(self, ctx, snap):
        if snap.version == self.last_version:
            return None
        self.last_version = snap.version
        for r in snap.open_rounds:
            if r.leader == ctx.team_id:
                continue
            won = sum(1 for o in snap.owners.values() if o == ctx.team_id)
            if won + self.pending > 0 or r.round_id in self.bid_rounds:
                continue
            bal = 0 if self.balance_bug else ctx.balance
            amount = int(bal * self.bid_mult)
            if amount <= r.high_bid:
                amount = r.high_bid + 1
            return r.round_id, max(1, amount)
        return None

    def on_bid_result(self, ctx, round_id, amount, ok, error):
        if ok:
            self.bid_rounds.add(round_id)
            self.pending += 1

    def on_tick(self, ctx):
        if ctx.tick < 1 or not ctx.my_stores:
            return
        sid = ctx.my_stores[0]
        live = ctx.my_contracts()
        n = len(live)
        covered = n > 0
        if n < self.max_contracts and not covered:
            for s in ctx.suppliers():
                if n >= self.max_contracts or covered:
                    break
                cid = ctx.sign_contract(sid, s["id"], min(self.qty, s["capacity"]), s["price"], self.dur)
                if cid is not None:
                    covered = True
                    n += 1
        sups = {s["id"]: s for s in ctx.suppliers()}
        for c in ctx.my_contracts():
            if c.store_id in self.priced:
                continue
            ctx.set_price(c.store_id, max(1, int(sups[c.supplier_id]["price"] * self.margin)))
            self.priced.add(c.store_id)


class NaiveRetry(Strategy):
    """The playbot as its author *intended* (= sim-ref HeuristicBot): bids
    frac*balance on every round until it owns one store, short legal
    contracts, price = cheapest supplier * margin. Models teams that patched
    the obvious bugs but kept the naive logic."""
    name = "naive_retry"

    def __init__(self, bid_mult=0.3, margin=1.6, qty=60, stores=1):
        self.bid_mult, self.margin, self.qty, self.stores = bid_mult, margin, qty, stores
        self.op = Operator(price_fixed(0), buffer=1.0)

    def auction_step(self, ctx, snap):
        if len(ctx.my_stores) >= self.stores:
            return None
        for r in snap.open_rounds:
            if r.leader == ctx.team_id:
                continue
            amt = int(ctx.balance * self.bid_mult)
            if amt > r.high_bid:
                return r.round_id, amt
        return None

    def on_tick(self, ctx):
        sups = sorted(ctx.suppliers(), key=lambda s: s["price"])
        price = int(sups[0]["price"] * self.margin)
        for sid in ctx.my_stores:
            if ctx.my_price(sid) != price:
                ctx.set_price(sid, price)
            if not any(c.store_id == sid for c in ctx.my_contracts()):
                for s in sups:
                    if s["capacity"] - s["used"] >= self.qty:
                        if ctx.sign_contract(sid, s["id"], self.qty, s["price"], ctx.max_duration):
                            break


# ======================================================================
# Shared smart-bot skeleton: Bidder for AUCTION + Operator for PLAYING
# ======================================================================
class SmartBase(Strategy):
    name = "smart"

    def __init__(self, bidder_mode="incremental", operator: Optional[Operator] = None, snipe_ms=700,
                 act_every=1, step_fn=None, time_aware=True):
        self.bidder = Bidder(self.cap, mode=bidder_mode, snipe_ms=snipe_ms, step_fn=step_fn, time_aware=time_aware)
        self.op = operator or Operator(price_competitive())
        self.act_every = act_every
        self._cap_cache = {}

    def cap(self, ctx: Ctx, r, snap: AuctionSnapshot):
        key = (r.round_id, snap.version, len(snap.closed), ctx.balance)
        if key not in self._cap_cache:
            self._cap_cache[key] = self.compute_cap(ctx, r, snap)
        return self._cap_cache[key]

    def compute_cap(self, ctx, r, snap):
        return None

    def auction_step(self, ctx, snap):
        return self.bidder.step(ctx, snap)

    def on_bid_result(self, ctx, round_id, amount, ok, error):
        self.bidder.note_result(round_id, amount, ok)

    def on_playing_start(self, ctx):
        self.op.run(ctx)

    def on_tick(self, ctx):
        if ctx.tick == 0:
            return  # already handled in on_playing_start
        if (ctx.tick % self.act_every) == 0 or ctx.tick >= ctx.playing_ticks - 1:
            self.op.run(ctx)


def _mine(ctx, snap):
    return {s for s, o in snap.owners.items() if o == ctx.team_id}


def _remaining(ctx, snap):
    closed = {c[0] for c in snap.closed}
    open_ids = {r.store_id for r in snap.open_rounds}
    return [s.id for s in ctx.map.stores if s.id not in closed and s.id not in open_ids]


class ValueBidder(SmartBase):
    """(d) Balanced value-based bidder with cash reserve.

    cap = min(balance - reserve, shade * (V(store) - patience * V_alt))
    V = Valuer (expected marginal customers * profit/customer/tick * ticks).
    V_alt = value of the store I expect to still get by waiting: if the
    stores left after this round exceed the open slots of *active* rivals,
    I can probably buy a leftover cheaply later; V_alt = value of the
    (rival_slots+1)-th best remaining store, else 0.
    """
    name = "value"

    def __init__(self, shade=0.6, reserve=15000, patience=1.0, vpc=8.5, mode="incremental",
                 pricing=None, premium=1, snipe_ms=450, cheap_floor=2500, time_aware=True):
        super().__init__(bidder_mode=mode, snipe_ms=snipe_ms, time_aware=time_aware,
                         operator=Operator(pricing or price_competitive(0, 3), premium=premium))
        self.shade, self.reserve, self.patience = shade, reserve, patience
        self.valuer = Valuer(v_per_customer=vpc)
        self.cheap_floor = cheap_floor
        self.last_active = {}
        self._seen_counts = {}

    def _active_rival_slots(self, ctx, snap):
        n_closed = len(snap.closed)
        for t, cnt in snap.bidders_seen.items():
            if cnt != self._seen_counts.get(t, 0):
                self._seen_counts[t] = cnt
                self.last_active[t] = n_closed
        slots = 0
        for t in ctx.team_ids:
            if t == ctx.team_id:
                continue
            owned = sum(1 for o in snap.owners.values() if o == t)
            if owned >= ctx.max_stores:
                continue
            # teams silent for 6+ rounds (or never, after round 4) are treated as inactive
            la = self.last_active.get(t)
            if (la is None and n_closed >= 4) or (la is not None and n_closed - la > 6):
                continue
            slots += ctx.max_stores - owned
        return slots

    def compute_cap(self, ctx, r, snap):
        mine = _mine(ctx, snap)
        my_slots = ctx.max_stores - len(mine)
        if my_slots <= 0:
            return None
        V = self.valuer.value(ctx, r.store_id, snap, mine)
        rem = _remaining(ctx, snap)
        rival_slots = self._active_rival_slots(ctx, snap)
        alt = 0.0
        if self.patience > 0 and len(rem) - rival_slots >= my_slots:
            vals = sorted((self.valuer.value(ctx, s, snap, mine) for s in rem), reverse=True)
            idx = min(len(vals) - 1, rival_slots + my_slots - 1)
            alt = vals[idx] if vals else 0.0
        v_eff = V - self.patience * alt
        cap = self.shade * v_eff
        if cap < self.cheap_floor and V > 0:
            # always worth picking a store up for (almost) nothing
            cap = min(self.cheap_floor, self.shade * V)
        budget = ctx.balance - self.reserve * my_slots
        return max(0, min(cap, budget))


class TrackedValue(ValueBidder):
    """ValueBidder + RivalTracker (observe only; see validate_tracker.py)."""
    name = "value_tracked"

    def __init__(self, **kw):
        super().__init__(**kw)
        from .tracker import RivalTracker
        self.tracker = RivalTracker()

    def on_playing_start(self, ctx):
        self.tracker.observe(ctx)
        super().on_playing_start(ctx)

    def on_tick(self, ctx):
        if ctx.tick > 0:
            self.tracker.observe(ctx)
        super().on_tick(ctx)


class Adaptive(ValueBidder):
    """Candidate 'robust' bidder (recommended baseline for our bot).

    * scarcity-aware: rival demand = open slots of ACTIVE rivals (seen
      leading at least once recently); if the stores left after this round
      cannot cover that demand + ours, the first store is SECURED
      (cap up to secure_frac * V) -> never DNQ;
    * otherwise patient: cap = shade * (V - V_alt) (cheap leftovers later);
    * second store always patient;
    * never bids above (richest rival-with-slots balance + 1): bids must be
      affordable, and leaderboard balances are public (GET /leaderboard);
    * mode 'late' (default): enter only in the last ~3 s, time-aware steps.
    """
    name = "adaptive"

    def __init__(self, secure_frac=0.85, margin_rounds=2, mode="late", **kw):
        kw.setdefault("shade", 0.6)
        kw.setdefault("patience", 1.0)
        super().__init__(mode=mode, **kw)
        self.secure_frac = secure_frac
        self.margin_rounds = margin_rounds

    def _update_strength(self, ctx, snap):
        if not hasattr(self, "max_led"):
            self.max_led = {}
        for r in snap.open_rounds:
            if r.leader is not None and r.leader != ctx.team_id:
                self.max_led[r.leader] = max(self.max_led.get(r.leader, 0), r.high_bid)
        for sid, w, price in snap.closed:
            if w is not None and w != ctx.team_id:
                self.max_led[w] = max(self.max_led.get(w, 0), price)

    def strong_rival_slots(self, ctx, snap, threshold):
        """Open slots of rivals that already showed they pay >= threshold."""
        slots = 0
        for t in ctx.team_ids:
            if t == ctx.team_id or self.max_led.get(t, 0) < threshold:
                continue
            slots += max(0, ctx.max_stores - sum(1 for o in snap.owners.values() if o == t))
        return slots

    def compute_cap(self, ctx, r, snap):
        mine = _mine(ctx, snap)
        my_slots = ctx.max_stores - len(mine)
        if my_slots <= 0:
            return None
        self._update_strength(ctx, snap)
        patient = super().compute_cap(ctx, r, snap) or 0
        rem_after = len(_remaining(ctx, snap))
        V = self.valuer.value(ctx, r.store_id, snap, mine)
        budget = ctx.balance - self.reserve * my_slots
        cap = patient
        if not mine:
            # scarcity = stores left after this round can't cover the slots of
            # rivals that demonstrably outbid patient prices (+ margin);
            # last resort: few rounds left and still no store.
            strong = self.strong_rival_slots(ctx, snap, max(2000, 0.5 * patient))
            if rem_after < strong + self.margin_rounds or rem_after < self.margin_rounds:
                cap = max(patient, min(budget + self.reserve, self.secure_frac * V))
        # affordability ceiling of rivals that could still win this store
        richest = 0
        for row in ctx.leaderboard():
            t = row["team"]
            if t == ctx.team_id:
                continue
            if sum(1 for o in snap.owners.values() if o == t) < ctx.max_stores:
                richest = max(richest, row["balance"])
        return max(0, min(cap, richest + 1, ctx.balance))


class Sniper(ValueBidder):
    """(e) Same valuation as ValueBidder, but silent until ~snipe_ms before
    the (never-extended) deadline, then bids high + small step."""
    name = "sniper"

    def __init__(self, snipe_ms=450, **kw):
        kw.setdefault("mode", "snipe")
        super().__init__(snipe_ms=snipe_ms, **kw)
        self.bidder.step_fn = lambda h: max(1, int(h * 0.03) + 25)


class MonopolyHunter(ValueBidder):
    """(b) Targets stores whose zones are least contested (few stores in zone,
    zone-mates already closed unsold / mine). Pays up for those, ignores
    contested ones until the late rounds, prices to profit-max (no rating
    penalty exists in a single-seller zone) and fills the shelf."""
    name = "monopoly"

    def __init__(self, max_rivals=0.9, shade=0.75, late_cap=4000, **kw):
        kw.setdefault("pricing", price_competitive(0, 2))
        super().__init__(shade=shade, patience=0.0, **kw)
        self.max_rivals = max_rivals
        self.late_cap = late_cap

    def expected_rivals(self, ctx, sid, snap, mine):
        m = ctx.map
        closed = {c[0] for c in snap.closed}
        p = self.valuer.p_own(ctx, snap)
        worst = 0.0
        for zid in m.stores[sid].zone_ids:
            riv = 0.0
            for s in m.zones[zid].store_ids:
                if s == sid or s in mine:
                    continue
                if s in snap.owners:
                    riv += 1
                elif s not in closed:
                    riv += p
            worst = max(worst, riv)
        return worst

    def compute_cap(self, ctx, r, snap):
        mine = _mine(ctx, snap)
        if ctx.max_stores - len(mine) <= 0:
            return None
        riv = self.expected_rivals(ctx, r.store_id, snap, mine)
        rounds_left = len(_remaining(ctx, snap))
        V = self.valuer.value(ctx, r.store_id, snap, mine)
        budget = ctx.balance - self.reserve * (ctx.max_stores - len(mine))
        if riv <= self.max_rivals:
            return max(0, min(budget, self.shade * V))
        if rounds_left <= 4 * (ctx.max_stores - len(mine)):
            return max(0, min(budget, self.late_cap, 0.5 * V))
        return min(budget, 300)  # token bid: grabs it if nobody wants it


class BigZoneFighter(SmartBase):
    """(c) Targets the highest-population stores (sum over served zones),
    pays up to `max_frac` of starting cash, and undercuts on price to win
    the rating war."""
    name = "bigzone"

    def __init__(self, top_k=8, max_frac=0.4, undercut=8, **kw):
        super().__init__(operator=Operator(price_profit(offset=undercut), premium=1))
        self.top_k, self.max_frac = top_k, max_frac
        self._top = None

    def compute_cap(self, ctx, r, snap):
        mine = _mine(ctx, snap)
        if len(mine) >= ctx.max_stores:
            return None
        if self._top is None:
            m = ctx.map
            pops = {s.id: sum(m.zones[z].population for z in s.zone_ids) for s in m.stores}
            self._top = set(sorted(pops, key=lambda s: -pops[s])[: self.top_k])
        rem = len(_remaining(ctx, snap))
        budget = ctx.balance - 10000 * (ctx.max_stores - len(mine))
        if r.store_id in self._top:
            return max(0, min(budget, self.max_frac * 100000))
        if rem < 3 * (ctx.max_stores - len(mine)):
            return max(0, min(budget, 15000))
        return None


class OverBidder(SmartBase):
    """Over-aggressive: wants a store NOW, pays up to frac*balance for the
    first stores it sees (winner's-curse archetype)."""
    name = "overbid"

    def __init__(self, frac=0.55, **kw):
        super().__init__(operator=Operator(price_profit(offset=2), premium=1))
        self.frac = frac

    def compute_cap(self, ctx, r, snap):
        if len(_mine(ctx, snap)) >= ctx.max_stores:
            return None
        return int(ctx.balance * self.frac)


class LLMAgent(SmartBase):
    """LLM-driven agent as observed in agent-match logs: slow (seconds per
    decision), opens ~30% of its ceiling and raises in big jumps, ceiling =
    'pop share * ~10 profit/customer/tick * ticks' heavily discounted;
    prices ~0.6 * reservation, contracts sized to demand at list+1, but
    only acts every few ticks in a 2 s-tick game."""
    name = "llm"
    latency_ms = (1500, 4000)
    think_ms = 2500

    def __init__(self, ceiling_frac=0.35, price_frac=0.6, act_every=4):
        super().__init__(operator=Operator(lambda c, s, u: int(c.reservation_price * price_frac), premium=1,
                                           buffer=1.15),
                         act_every=act_every, step_fn=lambda h: max(1000, int(h * 0.35)), time_aware=False)
        self.ceiling_frac = ceiling_frac

    def compute_cap(self, ctx, r, snap):
        mine = _mine(ctx, snap)
        if len(mine) >= ctx.max_stores:
            return None
        m = ctx.map
        cust = sum(m.zones[z].population / len(m.zones[z].store_ids) for z in m.stores[r.store_id].zone_ids)
        est = cust * 10 * ctx.playing_ticks * self.ceiling_frac
        return int(min(est, ctx.balance * 0.4))


class DeadStore(Strategy):
    """Wins a store if offered cheap, never stocks (worst-case DNQ-ish team
    that fails at PLAYING)."""
    name = "dead"

    def __init__(self, bid=500):
        self.bid = bid

    def auction_step(self, ctx, snap):
        if ctx.my_stores:
            return None
        for r in snap.open_rounds:
            if r.leader != ctx.team_id and r.high_bid < self.bid:
                return r.round_id, self.bid
        return None


def _stock_aware(strat):
    """Same strategy, Operator with stock-aware pricing (price >= reservation
    when the shelf will be empty -> no stockout rating penalty; scarcity
    price when stock < demand)."""
    strat.op.stock_aware = True
    return strat


# ======================================================================
REGISTRY = {
    # naive playbot clones (default flags = dead store bought for ~1)
    "naive_default": lambda: NaiveGo(),
    "naive_dur5": lambda: NaiveGo(dur=5),                         # fixed --contract-dur only
    "naive_tuned": lambda: NaiveGo(dur=5, qty=120, margin=1.7),   # tweaked flags
    "naive_retry": lambda: NaiveRetry(),
    "naive_retry_rich": lambda: NaiveRetry(bid_mult=0.5, margin=1.8, qty=100),
    # archetypes
    "llm": lambda: LLMAgent(),
    "overbid": lambda: OverBidder(),
    "dead": lambda: DeadStore(),
    # candidates
    "value": lambda: ValueBidder(),
    "value_nopatience": lambda: ValueBidder(patience=0.0),
    "value_aggr": lambda: ValueBidder(shade=0.85, patience=0.5, reserve=12000),
    "value_cheap": lambda: ValueBidder(shade=0.45, patience=1.0),
    "value_slow": lambda: ValueBidder(time_aware=False),          # fixed small raise steps
    "sniper": lambda: Sniper(),
    "value_tracked": lambda: TrackedValue(),
    "adaptive": lambda: Adaptive(),
    "adaptive_inc": lambda: Adaptive(mode="incremental"),
    "adaptive_snipe": lambda: Adaptive(mode="snipe", snipe_ms=450),
    "adaptive_snipe_sa": lambda: _stock_aware(Adaptive(mode="snipe", snipe_ms=450)),
    "monopoly": lambda: MonopolyHunter(),
    "bigzone": lambda: BigZoneFighter(),
}
