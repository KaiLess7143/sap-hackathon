"""Q4 + Q7: Monte-Carlo of the SEQUENTIAL auction with random store order.

Model (mechanics from AuctionService.java):
  * 24 rounds in a uniformly random order (Store has no equals/hashCode, rounds
    are created by iterating a HashSet<Store> -> effectively random per run).
  * Inside a round: one-shot bidders bid at open; reactive bidders escalate
    English-style (+1 increments) up to private caps; snipers place one last
    bid just before the hard deadline (no extension, 500 ms cooldown => one shot).
    A leading bid cannot be raised; the leader at the deadline wins and pays
    its own bid (SEQUENTIAL => no FALLBACK possible, see doc).
  * Post-auction value: equal-rating customer split among *owned* stores of
    each zone, monopoly-optimal pricing, profit/capita/tick from common.py,
    times selling ticks, times a capital-efficiency factor f(K/K_full) fitted
    on working_capital.py output.
  * Classification: a team with 0 stores is DNQ and ranks below every
    unclassified team regardless of net worth.

Rival archetypes:
  NAIVE  - reference playbot: one bid of max(f*balance, high+1) at the first
           round it sees, then never bids again (pendingBids is never reset).
  GREEDY - reactive, cap = f*balance on every round until it has 2 stores.
  VALUE  - reactive, cap = min(balance-20k, k*V_est) until 2 stores.
  SNIPER - sealed last-second bid of f*balance on every round until 2 stores.
  PATIENT- same policy family as ours (clones with random parameters).

Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python seq_auction_mc.py [--quick]
"""
from __future__ import annotations

import math
import random
import sys
from dataclasses import dataclass, field

from common import GAME_MAP, START_CASH, c_eff, max_duration, profit_per_capita_per_tick

NSTORE = len(GAME_MAP.stores)
STORE_ZONES = [s.zone_ids for s in GAME_MAP.stores]
ZPOP = [z.population for z in GAME_MAP.zones]
ZONE_STORES = [z.store_ids for z in GAME_MAP.zones]
W_FACTOR = None  # set per T

# capital efficiency f(K/K_full) fitted from working_capital.py (Ginger/Duneshade, D=5)
_F_PTS = [(0.0, 0.0), (0.025, 0.70), (0.05, 0.775), (0.1, 0.845), (0.25, 0.93), (0.5, 0.978), (1.0, 1.0)]


def cap_eff(x: float) -> float:
    if x >= 1:
        return 1.0
    for (x0, y0), (x1, y1) in zip(_F_PTS, _F_PTS[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return 1.0


@dataclass
class Econ:
    T: int
    c: float = 18.0

    def __post_init__(self):
        d = min(max_duration(self.T), 10)
        self.d = d
        if d < 2:
            self.pc, self.wpc = 0.0, 0.0
        else:
            ce = c_eff(self.c, d)
            R = 3 * GAME_MAP.avg_wholesale_cost
            self.pc = profit_per_capita_per_tick(ce)
            self.wpc = 1.5 * (R - ce) / (2 * R)  # units per capita per tick at p*
        self.sell = max(0, self.T - 1)

    def team_values(self, owner: list[int], cash: dict[int, int], quality: dict[int, float]) -> dict[int, float]:
        n_owned = [sum(1 for s in ZONE_STORES[z] if owner[s] >= 0) for z in range(len(ZPOP))]
        prof, kfull = {}, {}
        for s in range(NSTORE):
            t = owner[s]
            if t < 0:
                continue
            eff_pop = sum(ZPOP[z] / n_owned[z] for z in STORE_ZONES[s])
            prof[t] = prof.get(t, 0.0) + self.pc * eff_pop * self.sell
            kfull[t] = kfull.get(t, 0.0) + self.wpc * eff_pop * self.c * self.d
        out = {}
        for t, k in cash.items():
            p = prof.get(t, 0.0)
            f = cap_eff(k / kfull[t]) if kfull.get(t) else 1.0
            out[t] = k + p * f * quality.get(t, 1.0)
        return out

    def store_value_est(self, s: int, owner: list[int], remaining: set[int], frac_future: float) -> float:
        """Our estimate of a store's value given current owners and the expected
        fraction of not-yet-auctioned stores that will be bought."""
        v = 0.0
        for z in STORE_ZONES[s]:
            owned = sum(1 for x in ZONE_STORES[z] if owner[x] >= 0 and x != s)
            fut = sum(1 for x in ZONE_STORES[z] if x in remaining and x != s) * frac_future
            v += ZPOP[z] / (1 + owned + fut)
        return self.pc * v * self.sell

    def marginal_value_est(self, s: int, owner: list[int], remaining: set[int], frac_future: float, me: int) -> float:
        """Denial-aware marginal value for team `me`: our total share of s's zones
        with s, minus our share if we skip s (a rival then takes it w.p. frac)."""
        v = 0.0
        for z in STORE_ZONES[s]:
            mine = sum(1 for x in ZONE_STORES[z] if owner[x] == me and x != s)
            others = sum(1 for x in ZONE_STORES[z] if owner[x] >= 0 and owner[x] != me and x != s)
            fut = sum(1 for x in ZONE_STORES[z] if x in remaining and x != s) * frac_future
            with_s = (mine + 1) / (mine + 1 + others + fut)
            without = mine / (mine + others + fut + frac_future) if mine else 0.0
            v += ZPOP[z] * (with_s - without)
        return self.pc * v * self.sell


@dataclass
class Team:
    tid: int
    kind: str
    p: dict
    cash: int = START_CASH
    owned: list = field(default_factory=list)
    stuck: bool = False
    quality: float = 1.0


def policy_cap(team: Team, s: int, ctx) -> int:
    """Our policy family (also used by PATIENT rivals).
    params: gamma (patience: max fraction of START we pay in normal mode, scaled
    by relative store value), m (must-buy window in rounds), reserve."""
    p = team.p
    need = 2 - len(team.owned)
    if need <= 0:
        return 0
    econ, owner, remaining, rounds_left, rival_demand = ctx
    frac = min(1.0, rival_demand / max(1, rounds_left)) if rounds_left else 0.0
    if p.get("marg"):
        v = econ.marginal_value_est(s, owner, remaining, frac, team.tid)
        vals = [econ.marginal_value_est(x, owner, remaining, frac, team.tid) for x in remaining] or [v]
    else:
        v = econ.store_value_est(s, owner, remaining, frac)
        vals = [econ.store_value_est(x, owner, remaining, frac) for x in remaining] or [v]
    vbar = sum(vals) / len(vals)
    reserve = p["reserve"] if len(team.owned) == 0 else p["reserve2"]
    must = len(team.owned) == 0 and rounds_left <= p["m"]
    if must:
        return max(0, team.cash - 1000)
    rel = (v / vbar) if vbar > 0 else 1.0
    cap = int(p["gamma"] * START_CASH * rel ** p.get("beta", 1.0))
    # supply/demand pressure: rivals that can still outbid our patient cap need
    # more stores than remain -> raise the cap to sigma * (cash - reserve)
    if rival_demand + need >= rounds_left:
        cap = max(cap, int(p.get("sigma", 1.0) * (team.cash - reserve)))
    return max(0, min(team.cash - reserve, cap))


def rival_cap(team: Team, s: int, ctx) -> int:
    k = team.kind
    if len(team.owned) >= 2:
        return 0
    if k == "GREEDY" or k == "SNIPER":
        return int(team.p["f"] * team.cash)
    if k == "VALUE":
        econ, owner, remaining, rounds_left, rival_demand = ctx
        v = econ.store_value_est(s, owner, remaining, 0.67)
        return int(max(0, min(team.cash - 20000, team.p["k"] * v)))
    if k in ("PATIENT", "US"):
        return policy_cap(team, s, ctx)
    return 0


def run_auction(teams: list[Team], econ: Econ, rng: random.Random, us_snipe_fail=0.02, us_premium=0,
                log_prices=None):
    order = list(range(NSTORE))
    rng.shuffle(order)
    owner = [-1] * NSTORE
    remaining = set(order)
    for r, s in enumerate(order):
        remaining.discard(s)
        rounds_left = NSTORE - r
        high, leader = 0, None
        # 1) one-shot naive bidders at open
        naive = [t for t in teams if t.kind == "NAIVE" and not t.stuck and len(t.owned) < 2]
        rng.shuffle(naive)
        for t in naive:
            amt = max(int(t.p["f"] * t.cash), high + 1)
            if amt <= t.cash:
                high, leader = amt, t
                t.stuck = True
        # 2) reactive English phase
        caps = []
        for t in teams:
            if t.kind in ("GREEDY", "VALUE") and len(t.owned) < 2:
                rd = sum(2 - len(x.owned) for x in teams if x is not t and len(x.owned) < 2 and not x.stuck and x.cash > 10000)
                c = min(rival_cap(t, s, (econ, owner, remaining | {s}, rounds_left, rd)), t.cash)
                if c > high:
                    caps.append((c, rng.random(), t))
        caps.sort(key=lambda x: (-x[0], x[1]))
        if caps:
            top = caps[0]
            second = caps[1][0] if len(caps) > 1 else 0
            price = max(high, second) + 1
            if price <= top[0]:
                high, leader = price, top[2]
            elif second > high:  # equal caps: second one reached it first
                high, leader = second, caps[1][2]
        # 3) last-second snipes (one shot each, random arrival order)
        snipes = []
        for t in teams:
            if t.kind not in ("SNIPER", "PATIENT", "US") or len(t.owned) >= 2 or t is leader:
                continue
            rd = sum(2 - len(x.owned) for x in teams if x is not t and len(x.owned) < 2 and not x.stuck and x.cash > 10000)
            c = min(rival_cap(t, s, (econ, owner, remaining | {s}, rounds_left, rd)), t.cash)
            if c <= high:
                continue
            if t.kind == "SNIPER":
                amt = c
            else:
                prem = us_premium if t.kind == "US" else t.p.get("premium", 0)
                amt = min(c, high + 1 + prem)
            if t.kind == "US" and rng.random() < us_snipe_fail:
                continue
            snipes.append((rng.random(), amt, t))
        snipes.sort(key=lambda x: x[0])
        for _, amt, t in snipes:
            if amt > high and t is not leader:
                high, leader = amt, t
        if leader is not None:
            leader.cash -= high
            leader.owned.append(s)
            owner[s] = leader.tid
            if log_prices is not None:
                log_prices.append((r, high, leader.kind))
        elif log_prices is not None:
            log_prices.append((r, None, None))
    return owner


def evaluate(teams: list[Team], owner, econ: Econ):
    cash = {t.tid: t.cash for t in teams}
    q = {t.tid: t.quality for t in teams}
    nw = econ.team_values(owner, cash, q)
    # ranking: unclassified first (by nw), then DNQ (by nw)
    key = sorted(teams, key=lambda t: (0 if t.owned else 1, -nw[t.tid]))
    rank = {t.tid: i + 1 for i, t in enumerate(key)}
    return nw, rank


def make_rivals(mix: str, n: int, rng: random.Random) -> list[Team]:
    out = []
    for i in range(1, n):
        if mix == "naive":
            kind = "NAIVE"
        elif mix == "greedy":
            kind = rng.choice(["GREEDY", "GREEDY", "SNIPER", "VALUE"])
        elif mix == "mixed":
            kind = rng.choice(["NAIVE", "GREEDY", "VALUE", "SNIPER", "PATIENT"])
        elif mix == "smart":
            kind = rng.choice(["PATIENT", "PATIENT", "VALUE"])
        else:
            raise ValueError(mix)
        p = {}
        if kind == "NAIVE":
            p = {"f": rng.choice([0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5])}
        elif kind in ("GREEDY", "SNIPER"):
            p = {"f": rng.uniform(0.3, 0.9)}
        elif kind == "VALUE":
            p = {"k": rng.uniform(0.2, 0.6)}
        elif kind == "PATIENT":
            p = {"gamma": rng.choice([0.1, 0.2, 0.3, 0.5]), "m": rng.choice([3, 5, 8]), "reserve": 20000,
                 "reserve2": 10000, "beta": 1.0, "premium": rng.choice([0, 0, 50, 500])}
        t = Team(i, kind, p)
        t.quality = 0.01 if kind == "NAIVE" else 1.0
        out.append(t)
    return out


def simulate(policy: dict, mix: str, n: int, T: int, runs: int, seed: int = 1, us_kind="US", premium=0):
    econ = Econ(T)
    rng = random.Random(seed)
    res = {"nw": 0.0, "rank": 0.0, "dnq": 0, "win": 0, "nstores": 0.0, "spent": 0.0, "price1": 0.0}
    for _ in range(runs):
        us = Team(0, us_kind, dict(policy))
        if us_kind == "GREEDY":
            us.p = {"f": policy["f"]}
        teams = [us] + make_rivals(mix, n, rng)
        owner = run_auction(teams, econ, rng, us_premium=premium)
        nw, rank = evaluate(teams, owner, econ)
        res["nw"] += nw[0]
        res["rank"] += rank[0]
        res["dnq"] += 0 if us.owned else 1
        res["win"] += 1 if rank[0] == 1 else 0
        res["nstores"] += len(us.owned)
        res["spent"] += START_CASH - us.cash
    return {k: (v / runs if k not in ("dnq", "win") else v / runs) for k, v in res.items()}


POLICIES = {
    "greedy f=0.8 (reactive, buys ASAP)": ("GREEDY", {"f": 0.8}),
    "greedy f=0.5": ("GREEDY", {"f": 0.5}),
    "patient g=0.05 m=4 s=1.0": ("US", {"gamma": 0.05, "m": 4, "reserve": 20000, "reserve2": 10000, "beta": 1.0, "sigma": 1.0}),
    "patient g=0.10 m=4 s=1.0": ("US", {"gamma": 0.10, "m": 4, "reserve": 20000, "reserve2": 10000, "beta": 1.0, "sigma": 1.0}),
    "patient g=0.10 m=6 s=0.5": ("US", {"gamma": 0.10, "m": 6, "reserve": 20000, "reserve2": 10000, "beta": 1.0, "sigma": 0.5}),
    "patient g=0.20 m=6 s=0.5": ("US", {"gamma": 0.20, "m": 6, "reserve": 20000, "reserve2": 10000, "beta": 1.0, "sigma": 0.5}),
    "patient g=0.20 m=6 s=0.3 b=2": ("US", {"gamma": 0.20, "m": 6, "reserve": 20000, "reserve2": 10000, "beta": 2.0, "sigma": 0.3}),
    "patient g=0.35 m=6 s=0.5": ("US", {"gamma": 0.35, "m": 6, "reserve": 20000, "reserve2": 10000, "beta": 1.0, "sigma": 0.5}),
    "patient g=0.20 m=6 s=0.3 b=2 +denial(marginal value)": ("US", {"gamma": 0.20, "m": 6, "reserve": 20000, "reserve2": 10000, "beta": 2.0, "sigma": 0.3, "marg": True}),
}


def main():
    quick = "--quick" in sys.argv
    runs = 150 if quick else 600
    print("## Sequential auction MC: our policy vs rival mixes (T=50 unless noted)")
    print("Metrics: mean net worth, mean rank (1=best; DNQ ranked last), P(DNQ), P(rank 1), mean #stores, mean spent.")
    for n in (2, 4, 8, 16):
        for mix in ("naive", "greedy", "mixed", "smart"):
            print(f"\n### N={n} teams, rivals={mix}")
            print("| our policy | E[NW] | E[rank] | P(DNQ) | P(win) | stores | spent |")
            print("|---|---|---|---|---|---|---|")
            for name, (kind, pol) in POLICIES.items():
                r = simulate(pol, mix, n, 50, runs, seed=n * 100 + ("naive", "greedy", "mixed", "smart").index(mix), us_kind=kind)
                print(f"| {name} | {r['nw']:,.0f} | {r['rank']:.2f} | {r['dnq']:.3f} | {r['win']:.3f} | {r['nstores']:.2f} | {r['spent']:,.0f} |")

    print("\n## Effect of game length (N=8, mixed rivals)")
    print("| T | policy | E[NW] | E[rank] | P(DNQ) | P(win) | spent |")
    print("|---|---|---|---|---|---|---|")
    for T in (16, 50, 100, 200, 500):
        for name in ("greedy f=0.8 (reactive, buys ASAP)", "patient g=0.10 m=6 s=0.5", "patient g=0.20 m=6 s=0.3 b=2"):
            kind, pol = POLICIES[name]
            r = simulate(pol, "mixed", 8, T, runs // 2, seed=T, us_kind=kind)
            print(f"| {T} | {name} | {r['nw']:,.0f} | {r['rank']:.2f} | {r['dnq']:.3f} | {r['win']:.3f} | {r['spent']:,.0f} |")

    print("\n## Price paid by round position (N=8, mixed rivals, we play patient g=0.10 m=6 s=0.5)")
    econ = Econ(50)
    rng = random.Random(7)
    buckets = {i: [] for i in range(0, 24, 4)}
    nobid = {i: 0 for i in range(0, 24, 4)}
    tot = {i: 0 for i in range(0, 24, 4)}
    for _ in range(runs):
        us = Team(0, "US", dict(POLICIES["patient g=0.10 m=6 s=0.5"][1]))
        teams = [us] + make_rivals("mixed", 8, rng)
        lp = []
        run_auction(teams, econ, rng, log_prices=lp)
        for r, price, kind in lp:
            b = (r // 4) * 4
            tot[b] += 1
            if price is None:
                nobid[b] += 1
            else:
                buckets[b].append(price)
    print("| rounds | mean clearing price (sold) | median | P(unsold) |")
    print("|---|---|---|---|")
    for b in sorted(buckets):
        v = sorted(buckets[b])
        med = v[len(v) // 2] if v else 0
        mean = sum(v) / len(v) if v else 0
        print(f"| {b+1}-{b+4} | {mean:,.0f} | {med:,} | {nobid[b]/tot[b]:.2f} |")


if __name__ == "__main__":
    main()
