"""S4 - full-game comparison of contract policies in the validated simulator
(hypotheses 1, 2, 4, 5, 6).

Setup: default map, 8 teams x 2 stores (the 16 highest-demand stores; the
auction is bypassed), every store priced at a fixed PRICE (pricing is another
agent's domain - kept constant so only the supply policy differs).
Team 0 ("me") runs the policy under test; teams 1..7 run the baseline.
For each policy we rotate which store pair team 0 owns (8 rotations) and
report the mean final net-worth delta vs. team 0 running the baseline in the
exact same world (paired comparison).

Supply policy knobs:
  mode      'hold'   : chain contracts of d ticks, each delivers d-1 times
            'cancel' : cancel every contract after d-2 deliveries (tick endTick-1)
  q_mult    quantityPerTick = ceil(forecast willing demand * q_mult)
            (forecast = exact demand formula with public ratings/populations)
  q_fixed   alternatively a fixed quantity (e.g. the shelf capacity)
  premium   offeredPrice = listed price + premium
  streams   split each store's supply into n staggered sub-contracts
  t1_trick  price = 1,000,000 before tick 1 (no stock yet -> no willing demand
            -> no stockout penalty), then PRICE
Supplier choice: cheapest listed price whose visible free capacity
(capacity - ACTIVE used - my own submissions this tick) fits the quantity.
Queue fallback: a contract still QUEUED one tick after submission whose
supplier has no visible room is cancelled (80% back) and re-submitted.
"""
from __future__ import annotations

import argparse
import math
import random
import statistics
from dataclasses import dataclass, field, replace

from common import make_engine, max_duration, load_map
from bot.training.simulator.rules import java_round

PRICE = 33


@dataclass
class Policy:
    mode: str = "hold"
    q_mult: float = 1.0
    q_fixed: int | None = None
    premium: int = 0
    streams: int = 1
    t1_trick: bool = False
    endgame_stop: bool = True  # never sign when no delivery can arrive before the end
    split: bool = False  # fill the cheapest suppliers' leftover capacity with several contracts
    premium_contested_only: bool = True  # premium only on suppliers inside the expected-demand ladder


@dataclass
class Stats:
    min_cash: int = 10**12
    failed_sign: int = 0
    queued_cancels: int = 0
    contracts: int = 0
    stockout_ticks: int = 0
    sold: int = 0
    paid_deliveries: int = 0
    actual_deliveries: int = 0
    spent: int = 0
    refunded: int = 0
    by_price: dict = field(default_factory=dict)  # listed price -> paid delivery units


class Agent:
    def __init__(self, tid: int, pol: Policy, rng: random.Random):
        self.tid, self.pol, self.rng = tid, pol, rng
        self.st = Stats()
        self.meta = {}  # contract id -> (store, stream)

    # exact willing-demand forecast from public info (ratings, owners, populations)
    def forecast(self, eng, sid):
        R = 3 * eng.map.avg_wholesale_cost
        tot = 0
        for zid in eng.map.stores[sid].zone_ids:
            z = eng.map.zones[zid]
            el = [s for s in z.store_ids if eng.store_owner[s] != -1]
            rs = sum(eng.store_rating[s] for s in el)
            cust = java_round(z.population * eng.store_rating[sid] / rs)
            tot += java_round(java_round(cust * 1.5) * max(0.0, 1 - PRICE / R))
        return tot

    def act(self, eng, pending_used):
        team = eng.teams[self.tid]
        c_now = eng.tick
        N = eng.playing_ticks
        d = max_duration(N)
        if self.pol.t1_trick:
            for sid in team.owned_stores:
                eng.set_price(self.tid, sid, 1_000_000 if c_now == 0 else PRICE)
        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]
        # 1) cancel policy: cancel ACTIVE contracts at endTick-1 (needs d>=3: k=d-2 deliveries)
        mode = self.pol.mode if d >= 3 else "hold"
        if mode == "cancel":
            for c in live:
                if c.status == "ACTIVE" and c.end_tick - 1 == c_now:
                    self.st.refunded += eng.cancel_contract(self.tid, c.id) or 0
        # 2) queue fallback
        for c in live:
            if c.status == "QUEUED" and c_now > c.submitted_tick:
                sup = eng.map.suppliers[c.supplier_id]
                free = sup.capacity_per_tick - eng.supplier_used_capacity[c.supplier_id] - pending_used[c.supplier_id]
                if free < c.quantity_per_tick:
                    self.st.refunded += eng.cancel_contract(self.tid, c.id) or 0
                    self.st.queued_cancels += 1
        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]
        # 3) gap filler: make sure the tick c+2 (earliest a new contract can deliver) gets q_target
        last_off = 1 if mode == "cancel" else 0
        t_next = c_now + 2
        if self.pol.endgame_stop and t_next > N:
            self.st.min_cash = min(self.st.min_cash, team.balance)
            return

        def delivers(c, t):
            start = c.start_tick if c.status == "ACTIVE" else c_now + 1
            return start < t <= c.end_tick - last_off

        for sid in sorted(team.owned_stores):
            if self.pol.q_fixed is not None:
                q_target = self.pol.q_fixed
            else:
                q_target = math.ceil(self.forecast(eng, sid) * self.pol.q_mult)
            have = sum(c.quantity_per_tick for c in live if c.store_id == sid and delivers(c, t_next))
            gap = q_target - have
            if gap <= max(0, int(0.03 * q_target)):  # tolerate tiny gaps instead of a new contract
                continue
            n = self.pol.streams if c_now == 0 else 1
            for stream in range(n):
                part = math.ceil(gap / n) if stream < n - 1 else gap - math.ceil(gap / n) * (n - 1)
                if part <= 0:
                    continue
                dur = d
                if n > 1:  # stagger the first contracts so renewals are spread out
                    period = d - 1 - last_off
                    dur = max(2 + last_off, d - (stream * period) // n)
                need = part
                # allocate over the supplier ladder using VISIBLE free capacity
                # (capacity - ACTIVE used - my own submissions this tick; rivals' queue is hidden)
                for s in sorted(eng.map.suppliers, key=lambda s: (s.price_per_unit, s.id)):
                    free = s.capacity_per_tick - eng.supplier_used_capacity[s.id] - pending_used[s.id]
                    take = min(need, free) if self.pol.split else (need if free >= need else 0)
                    if take <= 0:
                        continue
                    prem = self.pol.premium if (not self.pol.premium_contested_only or s.id in contested(eng)) else 0
                    cid = eng.sign_contract(self.tid, sid, s.id, take, s.price_per_unit + prem, dur)
                    if cid is None:
                        self.st.failed_sign += 1
                        break
                    self.st.contracts += 1
                    self.st.spent += eng.teams[self.tid].contracts[cid].original_cost
                    pending_used[s.id] += take
                    need -= take
                    if need <= 0:
                        break
        self.st.min_cash = min(self.st.min_cash, team.balance)


_CONTESTED = {}


def contested(eng):
    """Suppliers (cheapest first) whose cumulative capacity is below the expected market demand at the
    revenue-max price: est = sum(pop) * 1.5 * 0.5. Only these are worth a premium."""
    key = id(eng.map)
    if key not in _CONTESTED:
        est = sum(z.population for z in eng.map.zones) * 1.5 * 0.5
        out, cum = set(), 0
        for s in sorted(eng.map.suppliers, key=lambda s: (s.price_per_unit, s.id)):
            if cum >= est:
                break
            out.add(s.id)
            cum += s.capacity_per_tick
        _CONTESTED[key] = out
    return _CONTESTED[key]


def owners_for(rotation: int, gm, n_teams=8):
    from s3_supply_demand import willing_by_store
    _, pools = willing_by_store(gm, set(range(len(gm.stores))), lambda s: 0)
    top16 = sorted(range(len(gm.stores)), key=lambda s: -pools[s])[:2 * n_teams]
    rng = random.Random(1234)
    rng.shuffle(top16)
    pairs = [top16[2 * i:2 * i + 2] for i in range(n_teams)]
    # team 0 gets pair `rotation`
    pairs = pairs[rotation:] + pairs[:rotation]
    return {sid: t for t, pair in enumerate(pairs) for sid in pair}


def play(me: Policy, rival: Policy, rotation: int, playing_ticks=50, start_cash=100_000,
         rival_cash=100_000, seed=0, penalty=20):
    from common import GameRules
    gm = load_map()
    owners = owners_for(rotation, gm)
    eng = make_engine(playing_ticks=playing_ticks, owners=owners, starting_balance=rival_cash,
                      rules=GameRules(contract_cancel_penalty_percent=penalty))
    eng.teams[0].balance = start_cash
    for sid, t in owners.items():
        eng.set_price(t, sid, PRICE)
    rng = random.Random(seed)
    agents = [Agent(0, me, rng)] + [Agent(t, rival, rng) for t in range(1, 8)]
    while eng.phase == "PLAYING":
        order = agents[:]
        rng.shuffle(order)  # nobody systematically wins queue ties
        for a in order:
            # each team only knows its OWN submissions this tick (queuedQuantity hidden by default)
            a.act(eng, [0] * len(eng.map.suppliers))
        # instrumentation for team 0 deliveries / overflow / stockouts
        t0 = eng.teams[0]
        before = {sid: eng.store_stock[sid] for sid in t0.owned_stores}
        act0 = [c for c in t0.contracts.values()
                if c.status == "ACTIVE" and c.start_tick is not None and c.start_tick < eng.tick + 1 <= c.end_tick]
        paid = sum(c.quantity_per_tick for c in act0)
        for c in act0:
            lp = eng.map.suppliers[c.supplier_id].price_per_unit
            agents[0].st.by_price[lp] = agents[0].st.by_price.get(lp, 0) + c.quantity_per_tick
        rev0 = t0.total_revenue
        eng.step_tick()
        sold = (t0.total_revenue - rev0) // PRICE
        after = sum(eng.store_stock[sid] for sid in t0.owned_stores)
        st = agents[0].st
        st.paid_deliveries += paid
        st.actual_deliveries += after - sum(before.values()) + sold
        st.sold += sold
        if after == 0:
            st.stockout_ticks += 1
    # value of contracts still live at the end counts like a refund in net worth
    agents[0].st.refunded += sum(c.cancellation_value(eng.tick, penalty) for c in eng.teams[0].contracts.values()
                                 if c.status in ("QUEUED", "ACTIVE"))
    return eng.net_worth(0), agents[0].st, eng


SEEDS = (0, 1, 2)


def compare(name, me, rival, **kw):
    deltas, rows = [], []
    for seed in SEEDS:
        for rot in range(8):
            base, _, _ = play(rival, rival, rot, seed=seed, **kw)
            nw, st, eng = play(me, rival, rot, seed=seed, **kw)
            deltas.append(nw - base)
            rows.append((nw, st))
    nrun = len(rows)
    nws = [r[0] for r in rows]
    st = [r[1] for r in rows]
    waste = sum(s.paid_deliveries - s.actual_deliveries for s in st) / nrun
    print(f"{name:<44} NW {statistics.mean(nws):>9.0f}  dNW vs base {statistics.mean(deltas):>+8.0f} "
          f"(min {min(deltas):>+7.0f})  sold {statistics.mean(s.sold for s in st):>6.0f}  "
          f"overflow {waste:>5.0f}  minCash {min(s.min_cash for s in st):>7}  "
          f"#ctr {statistics.mean(s.contracts for s in st):>4.0f}  qCancel {statistics.mean(s.queued_cancels for s in st):>4.1f}  "
          f"failSign {statistics.mean(s.failed_sign for s in st):>4.1f}")
    net = sum(s.spent - s.refunded for s in st)
    units = sum(s.actual_deliveries for s in st)
    mix = {}
    for s in st:
        for k, v in s.by_price.items():
            mix[k] = mix.get(k, 0) + v
    tot = sum(mix.values()) or 1
    print(f"{'':<44} net supply cost/delivered unit {net/max(units,1):6.2f}   supplier mix (listed price: share) "
          + ", ".join(f"{k}:{100*v/tot:.0f}%" for k, v in sorted(mix.items())))
    return statistics.mean(deltas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticks", type=int, nargs="*", default=[50])
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--param", action="store_true", help="game-length sweep (20/30/100/200 ticks), 2 seeds")
    args = ap.parse_args()
    base = Policy()
    if args.param:
        global SEEDS
        SEEDS = (0, 1)
        for T in (20, 30, 100, 200):
            print(f"\n######## playingTicks={T} d_max={max_duration(T)}")
            compare("baseline HOLD (=0)", base, base, playing_ticks=T)
            compare("HOLD +split +premium1", replace(base, split=True, premium=1), base, playing_ticks=T)
            compare("CANCEL +split +premium1", replace(base, mode="cancel", split=True, premium=1), base, playing_ticks=T)
        return
    for T in args.ticks:
        print(f"\n######## playingTicks={T}  (d_max={max_duration(T)}), price {PRICE}, rivals = baseline HOLD q=forecast")
        compare("baseline HOLD q=forecast (sanity, =0)", base, base, playing_ticks=T)
        compare("HOLD +split (fill cheap leftovers)", replace(base, split=True), base, playing_ticks=T)
        compare("HOLD +premium1", replace(base, premium=1), base, playing_ticks=T)
        compare("HOLD +split +premium1", replace(base, split=True, premium=1), base, playing_ticks=T)
        compare("CANCEL q=forecast", replace(base, mode="cancel"), base, playing_ticks=T)
        compare("CANCEL +premium1", replace(base, mode="cancel", premium=1), base, playing_ticks=T)
        compare("CANCEL +split", replace(base, mode="cancel", split=True), base, playing_ticks=T)
        compare("CANCEL +split +premium1", replace(base, mode="cancel", split=True, premium=1), base, playing_ticks=T)
        compare("CANCEL +split 3 streams", replace(base, mode="cancel", split=True, streams=3), base, playing_ticks=T)
        if args.quick:
            continue
        compare("CANCEL +split +premium1 3 streams", replace(base, mode="cancel", split=True, premium=1, streams=3), base, playing_ticks=T)
        compare("CANCEL +split +premium2", replace(base, mode="cancel", split=True, premium=2), base, playing_ticks=T)
        compare("CANCEL +split +premium1 on ALL suppliers", replace(base, mode="cancel", split=True, premium=1, premium_contested_only=False), base, playing_ticks=T)
        compare("CANCEL +split q*1.05", replace(base, mode="cancel", split=True, q_mult=1.05), base, playing_ticks=T)
        compare("CANCEL +split q*0.9", replace(base, mode="cancel", split=True, q_mult=0.9), base, playing_ticks=T)
        compare("CANCEL +split +t1_trick", replace(base, mode="cancel", split=True, t1_trick=True), base, playing_ticks=T)
        compare("HOLD q=400 fixed (naive overfill)", replace(base, q_fixed=400), base, playing_ticks=T)
        compare("HOLD no endgame stop", replace(base, endgame_stop=False), base, playing_ticks=T)
    T = args.ticks[0]
    smart = replace(base, mode="cancel", split=True)
    print(f"\n######## Everyone smart (all teams CANCEL+split), playingTicks={T}")
    compare("CANCEL+split vs same (=0)", smart, smart, playing_ticks=T)
    compare("  +premium 1", replace(smart, premium=1), smart, playing_ticks=T)
    compare("  +premium 3", replace(smart, premium=3), smart, playing_ticks=T)
    smart1 = replace(smart, premium=1)
    print(f"\n######## Everyone CANCEL+split+premium1, playingTicks={T}")
    compare("same (=0)", smart1, smart1, playing_ticks=T)
    compare("  premium 2", replace(smart1, premium=2), smart1, playing_ticks=T)
    compare("  premium 4", replace(smart1, premium=4), smart1, playing_ticks=T)
    compare("  HOLD (lose the over-count), premium 1", replace(smart1, mode="hold"), smart1, playing_ticks=T)
    compare("  3 streams", replace(smart, streams=3), smart, playing_ticks=T)
    compare("  HOLD+split instead (lose the over-count)", replace(smart, mode="hold"), smart, playing_ticks=T)

    print(f"\n######## Working capital: CANCEL+split with reduced cash after auction (rivals 100k), T={T}")
    for cash in (5_000, 10_000, 15_000, 20_000, 30_000, 50_000, 100_000):
        compare(f"  start cash {cash} (look at NW-cash)", smart1, base, playing_ticks=T, start_cash=cash)


if __name__ == "__main__":
    main()
