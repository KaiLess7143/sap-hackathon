"""Critic A, conflicts 2 + 3, on doc 05's harness (imported read-only).

New strategies (registered at import time so worker processes see them):
  mono_safe  : doc 05 `monopoly` (token bids on contested stores, 0.75 V on
               monopoly-eligible ones) + ONLY the anti-DNQ securing rule of
               `adaptive` + richest+1 ceiling.  Isolates "idea vs implementation".
  mono_snipe : `adaptive_snipe` + monopoly preference (pays up to 0.75 V for a
               store whose zone-mates are already closed unsold / mine).
  adaptive_snipe_d{100,200,300,700}: snipe offset sweep.
  richest1   : adaptive_snipe that, once a round's cap >= richest eligible
               rival balance + 1, bids exactly that immediately (doc 01 §6.3 /
               doc 05 E3 used as a BID, not as a ceiling).

Suites:
  probe   : 3 fields x {8,16,24} teams, probes x 80 games, common seeds.
  deviate : 8 / 12 / 16 seats of one strategy (all-patient world) with one seat
            replaced by a deviator -> does deviating pay? (equilibrium check)
  audit   : per closed round: clearing price vs richest-eligible-balance+1.

Run (from this folder):
  source ".../bot/training/.venv/bin/activate"
  export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:$PWD:$PWD/../.."
  python tourney_ext.py probe|deviate|audit|snipe
"""
from __future__ import annotations

import random
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

HERE = "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts"
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from tournament.harness import Game, default_map  # noqa: E402
from tournament.run_tournament import MIXES, expand  # noqa: E402
from tournament.strategies import REGISTRY, Adaptive, MonopolyHunter, _mine, _remaining  # noqa: E402


def _richest(ctx, snap):
    r = 0
    for row in ctx.leaderboard():
        t = row["team"]
        if t == ctx.team_id:
            continue
        if sum(1 for o in snap.owners.values() if o == t) < ctx.max_stores:
            r = max(r, row["balance"])
    return r


class MonoSafe(Adaptive):
    name = "mono_safe"

    def __init__(self, mono_pref_only=True, mode="incremental", snipe_ms=450, mono_shade=0.75):
        super().__init__(mode=mode, snipe_ms=snipe_ms)
        self.mono_pref_only = mono_pref_only
        self.mono_shade = mono_shade
        self.max_rivals = 0.9
        self.late_cap = 4000

    expected_rivals = MonopolyHunter.expected_rivals

    def compute_cap(self, ctx, r, snap):
        mine = _mine(ctx, snap)
        my_slots = ctx.max_stores - len(mine)
        if my_slots <= 0:
            return None
        self._update_strength(ctx, snap)
        V = self.valuer.value(ctx, r.store_id, snap, mine)
        budget = ctx.balance - self.reserve * my_slots
        riv = self.expected_rivals(ctx, r.store_id, snap, mine)
        rounds_left = len(_remaining(ctx, snap))
        if self.mono_pref_only:
            # literal doc 05 MonopolyHunter cap
            if riv <= self.max_rivals:
                cap = max(0, min(budget, self.mono_shade * V))
            elif rounds_left <= 4 * my_slots:
                cap = max(0, min(budget, self.late_cap, 0.5 * V))
            else:
                cap = min(budget, 300)
            patient = cap
        else:
            patient = ValuePatient(self, ctx, r, snap)
            cap = patient
            if riv <= self.max_rivals:
                cap = max(cap, min(budget, self.mono_shade * V))
        if not mine:  # adaptive's anti-DNQ rule, unchanged
            strong = self.strong_rival_slots(ctx, snap, max(2000, 0.5 * patient))
            rem_after = rounds_left
            if rem_after < strong + self.margin_rounds or rem_after < self.margin_rounds:
                cap = max(cap, min(budget + self.reserve, self.secure_frac * V))
        return max(0, min(cap, _richest(ctx, snap) + 1, ctx.balance))


def ValuePatient(self, ctx, r, snap):
    from tournament.strategies import ValueBidder
    return ValueBidder.compute_cap(self, ctx, r, snap) or 0


class Richest1(Adaptive):
    """adaptive_snipe, but when cap >= richest+1 it bids richest+1 at once."""
    name = "richest1"

    def __init__(self):
        super().__init__(mode="snipe", snipe_ms=450)

    def auction_step(self, ctx, snap):
        if len(ctx.my_stores) < ctx.max_stores and ctx.now_ms - self.bidder.last_sent >= 510:
            for r in snap.open_rounds:
                if r.leader == ctx.team_id or self.bidder.my_bid.get(r.round_id, -1) >= r.high_bid:
                    continue
                cap = self.cap(ctx, r, snap)
                if cap is None:
                    continue
                rich = _richest(ctx, snap) + 1
                if rich > r.high_bid and cap >= rich and r.ends_at_ms - ctx.now_ms > 200:
                    self.bidder.last_sent = ctx.now_ms
                    return r.round_id, rich
        return self.bidder.step(ctx, snap)


REGISTRY.setdefault("mono_safe", lambda: MonoSafe(mono_pref_only=True))
REGISTRY.setdefault("mono_snipe", lambda: MonoSafe(mono_pref_only=False, mode="snipe", snipe_ms=450))
REGISTRY.setdefault("richest1", lambda: Richest1())
class SecureActive(Adaptive):
    """adaptive_snipe + anti-DNQ trigger based on ALL recently-active rivals
    (not only 'strong' ones): secure the first store when the stores left after
    this round cannot cover the demand of active rivals (+margin).
      basis='slots' : demand = open slots of active rivals
      basis='zero'  : demand = active rivals that still own 0 stores"""

    def __init__(self, basis="slots", margin=2, secure_cash=None, **kw):
        kw.setdefault("mode", "snipe")
        kw.setdefault("snipe_ms", 450)
        super().__init__(**kw)
        self.basis, self.smargin = basis, margin
        self.secure_cash = secure_cash  # if set: secure cap = balance - secure_cash (DNQ insurance, not value)

    def compute_cap(self, ctx, r, snap):
        cap = super().compute_cap(ctx, r, snap)
        mine = _mine(ctx, snap)
        if cap is None or mine:
            return cap
        rem_after = len(_remaining(ctx, snap))
        if self.basis == "slots":
            demand = self._active_rival_slots(ctx, snap)
        else:
            n_closed = len(snap.closed)
            demand = 0
            for t in ctx.team_ids:
                if t == ctx.team_id or any(o == t for o in snap.owners.values()):
                    continue
                la = self.last_active.get(t)
                if self.basis == "zero" and ((la is None and n_closed >= 4) or (la is not None and n_closed - la > 6)):
                    continue  # basis 'zero_all' counts every 0-store rival (rejected snipes are invisible)
                demand += 1
        if rem_after < demand + self.smargin:
            V = self.valuer.value(ctx, r.store_id, snap, mine)
            secure = min(ctx.balance, self.secure_frac * V)
            if self.secure_cash is not None:
                secure = max(secure, ctx.balance - self.secure_cash)
            cap = max(cap, min(secure, _richest(ctx, snap) + 1))
        return cap


class Hybrid(SecureActive):
    """RECOMMENDED candidate: patient rounds -> snipe (high + small step);
    rounds where the anti-DNQ trigger fires -> time-aware incremental proxy
    bidding up to the secure cap (a snipe only bids high+step, so with many
    simultaneous snipers it cannot express a high secure cap)."""

    def __init__(self, margin=6, basis="zero", secure_cash=None, **kw):
        super().__init__(basis=basis, margin=margin, secure_cash=secure_cash, **kw)
        from tournament.common import Bidder
        self.inc = Bidder(self.cap, mode="incremental")
        self._securing = set()

    def compute_cap(self, ctx, r, snap):
        before = super(SecureActive, self).compute_cap(ctx, r, snap)
        cap = super().compute_cap(ctx, r, snap)
        if cap is not None and before is not None and cap > before:
            self._securing.add(r.round_id)
        return cap

    def auction_step(self, ctx, snap):
        for r in snap.open_rounds:
            self.cap(ctx, r, snap)
        if any(r.round_id in self._securing for r in snap.open_rounds) and not ctx.my_stores:
            self.inc.last_sent = max(self.inc.last_sent, self.bidder.last_sent)
            out = self.inc.step(ctx, snap)
            if out:
                self.bidder.last_sent = self.inc.last_sent
            return out
        self.bidder.last_sent = max(self.bidder.last_sent, self.inc.last_sent)
        return self.bidder.step(ctx, snap)

    def on_bid_result(self, ctx, round_id, amount, ok, error):
        self.bidder.note_result(round_id, amount, ok)
        self.inc.note_result(round_id, amount, ok)


# anti-DNQ hardened variants for the ~20-team scarcity regime (critic C fact: worst
# classification across 3 rounds dominates the combined standings)
REGISTRY.setdefault("secure_act", lambda: SecureActive(basis="slots", margin=2))
REGISTRY.setdefault("secure_act0", lambda: SecureActive(basis="zero", margin=3))
for _m in (6, 10):
    REGISTRY.setdefault(f"secure_act0_m{_m}", (lambda m: (lambda: SecureActive(basis="zero", margin=m)))(_m))
    REGISTRY.setdefault(f"secure_act0_m{_m}_f1", (lambda m: (lambda: SecureActive(basis="zero", margin=m, secure_frac=1.0)))(_m))
REGISTRY.setdefault("hybrid_m6", lambda: Hybrid(margin=6))
REGISTRY.setdefault("hybrid_m3", lambda: Hybrid(margin=3))
REGISTRY.setdefault("hybrid_all_m3", lambda: Hybrid(margin=3, basis="zero_all"))
REGISTRY.setdefault("hybrid_cash", lambda: Hybrid(margin=3, basis="zero_all", secure_cash=20000))
REGISTRY.setdefault("hybrid_r1", lambda: Hybrid(margin=24, basis="zero_all"))
REGISTRY.setdefault("hybrid_r1_cash", lambda: Hybrid(margin=24, basis="zero_all", secure_cash=20000))
REGISTRY.setdefault("hybrid_cash40", lambda: Hybrid(margin=3, basis="zero_all", secure_cash=40000))
REGISTRY.setdefault("hybrid_all_m0", lambda: Hybrid(margin=0, basis="zero_all"))
REGISTRY.setdefault("secure_snipe", lambda: Adaptive(mode="snipe", snipe_ms=450, margin_rounds=24))
REGISTRY.setdefault("secure_inc", lambda: Adaptive(mode="incremental", margin_rounds=24))
REGISTRY.setdefault("secure_inc_full", lambda: Adaptive(mode="incremental", margin_rounds=24, secure_frac=1.0))
for _d in (100, 200, 300, 700):
    REGISTRY.setdefault(f"adaptive_snipe_d{_d}", (lambda d: (lambda: Adaptive(mode="snipe", snipe_ms=d)))(_d))


def play(args):
    labels, seed, ticks = args
    rng = random.Random(seed)
    labels = list(labels)
    rng.shuffle(labels)
    g = Game(default_map(), [(lab, REGISTRY[lab]()) for lab in labels], seed=seed, playing_ticks=ticks)
    res = g.play()
    e = g.engine
    out = []
    for r in res:
        d = dict(r.__dict__)
        # how many of this team's stores ended as zone monopolies (all zones single-owned-store)
        mono = 0
        for sid in r.stores:
            if all(sum(1 for s in e.map.zones[z].store_ids if e.store_owner[s] != -1) == 1 for z in e.map.stores[sid].zone_ids):
                mono += 1
        d["mono"] = mono
        out.append(d)
    # auction audit: rounds in id order, balances replayed
    rounds = sorted(e.auction_rounds.values(), key=lambda r: r.id)
    bal = {t: 100_000 for t in range(len(labels))}
    nst = defaultdict(int)
    audit = []
    for i, rd in enumerate(rounds):
        elig = [t for t in bal if nst[t] < 2]
        if rd.winner:
            w, price = rd.winner
            others = [bal[t] for t in elig if t != w]
            audit.append((i, price, max(others) + 1 if others else 1, labels[w]))
            bal[w] -= price
            nst[w] += 1
        else:
            audit.append((i, None, max([bal[t] for t in elig], default=0) + 1, None))
    return out, audit


def run(jobs, n=9):
    with ProcessPoolExecutor(max_workers=n) as ex:
        return list(ex.map(play, jobs, chunksize=2))


def agg(rows):
    nw = [r["net_worth"] for r in rows]
    return dict(n=len(rows), nw=statistics.mean(nw), rank=statistics.mean(r["rank"] for r in rows),
                win=100 * sum(r["rank"] == 1 for r in rows) / len(rows),
                dnq=100 * sum(r["classification"] == "DNQ" for r in rows) / len(rows),
                paid=statistics.mean(r["paid"] for r in rows), stores=statistics.mean(len(r["stores"]) for r in rows),
                mono=statistics.mean(r["mono"] for r in rows))


def fmt(lab, a):
    return (f"| {lab} | {a['nw']:,.0f} | {a['rank']:.2f} | {a['win']:.0f} | {a['dnq']:.0f} | {a['paid']:,.0f} | "
            f"{a['stores']:.2f} | {a['mono']:.2f} |")


HDR = "| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |\n|---|---|---|---|---|---|---|---|"


def suite_probe(probes, games=80, sizes=(8, 16, 24)):
    summary = defaultdict(list)
    for n in sizes:
        for fname, mix in MIXES.items():
            bg = expand(mix, n - 1)
            print(f"\n### probe vs {fname}, {n} teams ({games} games)\n\n{HDR}")
            for p in probes:
                raw = run([(bg + [p], 1 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                a = agg(rows)
                summary[p].append((fname, n, a))
                print(fmt(p, a))
    print("\n### robustness summary (mean of mean ranks over configs / worst / max DNQ)\n")
    print("| strategy | mean rank | worst rank | max DNQ% | mean NW |\n|---|---|---|---|---|")
    for p, lst in sorted(summary.items(), key=lambda kv: statistics.mean(a["rank"] for _, _, a in kv[1])):
        print(f"| {p} | {statistics.mean(a['rank'] for *_, a in lst):.2f} | {max(a['rank'] for *_, a in lst):.2f} | "
              f"{max(a['dnq'] for *_, a in lst):.0f} | {statistics.mean(a['nw'] for *_, a in lst):,.0f} |")


def suite_deviate(games=60):
    for base in ["adaptive_snipe", "mono_snipe"]:
        for n in (8, 12, 16):
            print(f"\n### world = {n} x {base}; one seat replaced by deviator ({games} games)\n\n{HDR}")
            for dev in [base] + [d for d in ["adaptive_snipe", "mono_snipe", "value_aggr", "value_nopatience", "overbid", "richest1", "sniper"] if d != base]:
                raw = run([([base] * (n - 1) + [dev], 500 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == dev][-1] for g, _ in raw]
                print(fmt(dev + (" (baseline)" if dev == base else ""), agg(rows)))


def suite_audit(games=120):
    for fname in ["mixed", "sharks"]:
        for n in (8, 16):
            raw = run([(expand(MIXES[fname], n), 900 + i, 50) for i in range(games)])
            by = defaultdict(list)
            for _, audit in raw:
                for i, price, rich, w in audit:
                    by[i // 4].append((price, rich))
            print(f"\n### audit {fname}-{n}: clearing price vs richest-eligible-rival+1 (= the 'certain win' bid)\n")
            print("| rounds | P(sold) | mean price (sold) | median price | mean richest+1 | median overpay of richest+1 vs price |")
            print("|---|---|---|---|---|---|")
            for b in sorted(by):
                v = by[b]
                sold = [(p, r) for p, r in v if p is not None]
                ps = [p for p, _ in sold]
                over = [r - p for p, r in sold]
                print(f"| {4*b+1}-{4*b+4} | {len(sold)/len(v):.2f} | {statistics.mean(ps) if ps else 0:,.0f} | "
                      f"{statistics.median(ps) if ps else 0:,.0f} | {statistics.mean(r for _, r in v):,.0f} | "
                      f"{statistics.median(over) if over else 0:,.0f} |")


def suite_snipe(games=80):
    probes = ["adaptive_snipe_d100", "adaptive_snipe_d200", "adaptive_snipe_d300", "adaptive_snipe", "adaptive_snipe_d700"]
    for fname, n in [("sharks", 8), ("sharks", 16), ("mixed", 8)]:
        bg = expand(MIXES[fname], n - 1)
        print(f"\n### snipe offset sweep vs {fname}-{n} (harness latency 30-150 ms one-way)\n\n{HDR}")
        for p in probes:
            raw = run([(bg + [p], 1 + i, 50) for i in range(games)])
            rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
            print(fmt(p, agg(rows)))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "probe"
    if what == "probe":
        suite_probe(["adaptive_snipe", "monopoly", "mono_safe", "mono_snipe", "richest1"])
    elif what == "deviate":
        suite_deviate()
    elif what == "audit":
        suite_audit()
    elif what == "n20":
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        suite_probe(["adaptive_snipe", "adaptive_inc", "value_aggr", "monopoly", "mono_safe",
                     "secure_snipe", "secure_inc", "secure_inc_full"], games=games, sizes=(20,))
    elif what == "n20b":
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 200
        suite_probe(["secure_act", "secure_act0"], games=games, sizes=(20,))
    elif what == "n20c":
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 400
        for fname in ["sharks", "mixed"]:
            bg = expand(MIXES[fname], 19)
            print(f"\n### probe vs {fname}, 20 teams ({games} games)\n\n{HDR}")
            for p in ["adaptive_snipe", "secure_act0", "secure_act0_m6", "secure_act0_m10", "secure_act0_m6_f1", "secure_act0_m10_f1", "secure_snipe"]:
                raw = run([(bg + [p], 1 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                print(fmt(p, agg(rows)))
    elif what == "hyb":
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 400
        for fname in ["sharks", "mixed", "naive_heavy"]:
            bg = expand(MIXES[fname], 19)
            print(f"\n### probe vs {fname}, 20 teams ({games} games)\n\n{HDR}")
            for p in ["adaptive_snipe", "secure_inc", "hybrid_m3", "hybrid_m6"]:
                raw = run([(bg + [p], 1 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                print(fmt(p, agg(rows)))
        for base in ["adaptive_snipe", "secure_inc", "hybrid_m6"]:
            print(f"\n### world = 20 x {base}; deviator ({games // 4} games)\n\n{HDR}")
            for dev in [base] + [d for d in ["hybrid_m6", "hybrid_m3", "secure_inc", "adaptive_snipe"] if d != base]:
                raw = run([([base] * 19 + [dev], 700 + i, 50) for i in range(games // 4)])
                rows = [[r for r in g if r["label"] == dev][-1] for g, _ in raw]
                print(fmt(dev + (" (baseline)" if dev == base else ""), agg(rows)))
        for n in (8, 12):
            print(f"\n### surplus check: probe vs sharks/mixed, {n} teams ({games // 4} games)\n\n{HDR}")
            for fname in ["sharks", "mixed"]:
                bg = expand(MIXES[fname], n - 1)
                for p in ["adaptive_snipe", "hybrid_m6"]:
                    raw = run([(bg + [p], 1 + i, 50) for i in range(games // 4)])
                    rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                    print(fmt(f"{p} [{fname}-{n}]", agg(rows)))
    elif what == "hyb2":
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 400
        P = ["hybrid_all_m0", "hybrid_all_m3"]
        for fname in ["sharks", "mixed", "naive_heavy"]:
            bg = expand(MIXES[fname], 19)
            print(f"\n### probe vs {fname}, 20 teams ({games} games)\n\n{HDR}")
            for p in P:
                raw = run([(bg + [p], 1 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                print(fmt(p, agg(rows)))
        for base in ["adaptive_snipe", "secure_inc", "hybrid_all_m3"]:
            print(f"\n### world = 20 x {base}; deviator ({games // 2} games)\n\n{HDR}")
            for dev in [base] + [d for d in P if d != base]:
                raw = run([([base] * 19 + [dev], 700 + i, 50) for i in range(games // 2)])
                rows = [[r for r in g if r["label"] == dev][-1] for g, _ in raw]
                print(fmt(dev + (" (baseline)" if dev == base else ""), agg(rows)))
        for n in (8, 12, 16):
            print(f"\n### other team counts ({games // 4} games)\n\n{HDR}")
            for fname in ["sharks", "mixed"]:
                bg = expand(MIXES[fname], n - 1)
                for p in ["adaptive_snipe", "hybrid_all_m3"]:
                    raw = run([(bg + [p], 1 + i, 50) for i in range(games // 4)])
                    rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                    print(fmt(f"{p} [{fname}-{n}]", agg(rows)))
    elif what == "hyb3":
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 400
        P = ["hybrid_r1", "hybrid_r1_cash", "hybrid_cash"]
        for fname in ["sharks", "mixed", "naive_heavy"]:
            bg = expand(MIXES[fname], 19)
            print(f"\n### probe vs {fname}, 20 teams ({games} games)\n\n{HDR}")
            for p in P:
                raw = run([(bg + [p], 1 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                print(fmt(p, agg(rows)))
        for base in ["adaptive_snipe", "hybrid_all_m3", "hybrid_r1", "hybrid_r1_cash", "hybrid_cash"]:
            print(f"\n### world = 20 x {base}; deviator ({games // 2} games)\n\n{HDR}")
            for dev in [base] + [d for d in P if d != base]:
                raw = run([([base] * 19 + [dev], 700 + i, 50) for i in range(games // 2)])
                rows = [[r for r in g if r["label"] == dev][-1] for g, _ in raw]
                print(fmt(dev + (" (baseline)" if dev == base else ""), agg(rows)))
        for n in (8, 12, 16, 24):
            print(f"\n### other team counts ({games // 4} games)\n\n{HDR}")
            for fname in ["sharks", "mixed"]:
                bg = expand(MIXES[fname], n - 1)
                for p in ["adaptive_snipe", "hybrid_r1"]:
                    raw = run([(bg + [p], 1 + i, 50) for i in range(games // 4)])
                    rows = [[r for r in g if r["label"] == p][-1] for g, _ in raw]
                    print(fmt(f"{p} [{fname}-{n}]", agg(rows)))
    elif what == "n20dev":
        # all-patient / all-secure 20-team worlds with deviators
        games = int(sys.argv[2]) if len(sys.argv) > 2 else 100
        for base in ["adaptive_snipe", "secure_inc"]:
            print(f"\n### world = 20 x {base}; one seat replaced by deviator ({games} games)\n\n{HDR}")
            for dev in [base] + [d for d in ["adaptive_snipe", "secure_act", "secure_act0", "secure_act0_m6", "secure_act0_m10_f1", "secure_snipe", "secure_inc", "secure_inc_full", "value_aggr", "overbid"] if d != base]:
                raw = run([([base] * 19 + [dev], 700 + i, 50) for i in range(games)])
                rows = [[r for r in g if r["label"] == dev][-1] for g, _ in raw]
                print(fmt(dev + (" (baseline)" if dev == base else ""), agg(rows)))
    elif what == "snipe":
        suite_snipe()
