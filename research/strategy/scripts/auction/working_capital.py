"""Q3: working-capital constraint after the auction.

Contracts are prepaid in full (offeredPrice x qty x duration) and revenue only
arrives after deliveries + sales, so the cash left after the auction (K) caps
the ramp-up. This script runs the validated engine with a cash-aware "top-up"
operator (each tick it tops the delivery pipeline for tick t+2 up to the
forecast willing demand, as far as cash allows) and reports:

  * final operating profit as a function of K, for several contract lengths D,
  * the minimum K for >=99% of the unconstrained profit,
  * final net worth = K + profit(K) as a function of the auction bid B = 100k - K
    (one store, and two stores).

Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python working_capital.py
"""
from __future__ import annotations

import math

from common import (GAME_MAP, START_CASH, Operator, OperatorCfg, make_engine, run_playing, c_eff)


def sid_of(name):
    return next(s.id for s in GAME_MAP.stores if s.name == name)


class TopUpOperator(Operator):
    def __init__(self, team_id, d, cfg=None):
        super().__init__(team_id, cfg or OperatorCfg())
        self.d = d

    def pipeline(self, eng, sid, tick):
        q = 0
        for c in eng.teams[self.team_id].contracts.values():
            if c.store_id != sid or c.status not in ("ACTIVE", "QUEUED"):
                continue
            start = c.start_tick if c.status == "ACTIVE" else eng.tick + 1
            if start < tick <= c.end_tick:
                q += c.quantity_per_tick
        return q

    def act(self, eng):
        team = eng.teams[self.team_id]
        T = eng.playing_ticks
        d = min(self.d, eng.max_duration_ticks())
        sups = sorted(eng.map.suppliers, key=lambda s: (s.price_per_unit, s.id))
        for sid in sorted(team.owned_stores):
            ce = c_eff(sups[0].price_per_unit, d)
            price = self.choose_price(eng, sid, ce)
            if eng.store_price[sid] != price:
                eng.set_price(self.team_id, sid, price)
            if eng.tick + 2 > T or d < 2:
                continue
            cust = self.forecast_customers(eng, sid)
            target = min(self.willing(cust, price), GAME_MAP.stores[sid].shelf_capacity)
            short = target - self.pipeline(eng, sid, eng.tick + 2)
            if short <= 0:
                continue
            for s in sups:
                free = s.capacity_per_tick - self.projected_used(eng, s.id, eng.tick + 1)
                afford = team.balance // (s.price_per_unit * d)
                qq = min(short, free, afford)
                if qq <= 0:
                    continue
                if eng.sign_contract(self.team_id, sid, s.id, int(qq), s.price_per_unit, d) is not None:
                    short -= qq
                if short <= 0:
                    break
        self.min_cash = min(self.min_cash, team.balance)


def run(stores: list[int], K: int, T: int, d: int, rivals_k: int = 0) -> dict:
    own = {s: 0 for s in stores}
    eng = make_engine([0], T, own, cash={0: K})
    op = TopUpOperator(0, d)
    run_playing(eng, [op])
    return {"nw": eng.net_worth(0), "profit": eng.net_worth(0) - K, "min_cash": op.min_cash}


def main():
    cases = [
        ("Ginger (Sandsong 450, monopoly)", [sid_of("Ginger Salt Shop")]),
        ("Duneshade (Aloe 220, monopoly)", [sid_of("Duneshade Trade Depot")]),
        ("Malachite (800 pop, monopoly)", [sid_of("Malachite Salt Shop")]),
        ("Ginger + Malachite?  (no: same zone) -> Ginger + Badlands", [sid_of("Ginger Salt Shop"), sid_of("Badlands Spice Vault")]),
    ]
    Ks = [500, 1000, 2000, 5000, 10000, 20000, 30000, 40000, 60000, 100000]
    for T in (50, 100):
        print(f"\n### T = {T}: final operating profit (net worth - K) by cash K left after the auction")
        for label, stores in cases:
            print(f"\n**{label}**")
            print("| D | " + " | ".join(f"K={k:,}" for k in Ks) + " | K for 99% |")
            print("|---" * (len(Ks) + 2) + "|")
            ds = [2, 3, 4, 5] if T == 50 else [3, 5, 10]
            for d in ds:
                res = [run(stores, K, T, d)["profit"] for K in Ks]
                full = res[-1]
                k99 = next((K for K, r in zip(Ks, res) if r >= 0.99 * full), None)
                print(f"| {d} | " + " | ".join(f"{r:,}" for r in res) + f" | {k99:,} |")

    print("\n### T=50, D=5: final net worth if you pay B for the store(s) and keep K = 100k - B")
    Bs = [0, 20000, 40000, 60000, 70000, 80000, 90000, 95000, 98000, 99000, 99500]
    print("| store(s) | " + " | ".join(f"B={b:,}" for b in Bs) + " |")
    print("|---" * (len(Bs) + 1) + "|")
    for label, stores in cases:
        row = []
        for b in Bs:
            r = run(stores, START_CASH - b, 50, 5)
            row.append(r["nw"])
        print(f"| {label} | " + " | ".join(f"{x:,}" for x in row) + " |")
    print("\n### T=50: best D at low cash (Ginger monopoly)")
    for K in (1000, 3000, 10000):
        print(K, {d: run([sid_of("Ginger Salt Shop")], K, 50, d)["profit"] for d in (2, 3, 4, 5)})


if __name__ == "__main__":
    main()
