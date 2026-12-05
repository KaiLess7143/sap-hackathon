"""S6 - working capital: minimum cash after the auction so supply never stalls
(hypothesis 5).

Deterministic cash model with the exact contract timing from S1:
 - a contract signed after tick c costs q*price*d immediately, activates at
   c+1, delivers c+2..endTick (hold) or c+2..endTick-1 then is cancelled
   (refund 0.8*2*q*price) (cancel cycle);
 - every delivered unit sells the same tick at the store price (demand == q);
 - renewals are signed exactly when needed (gap filler, like S4).
Reports the minimum starting cash for which no contract ever has to be
skipped, and the cash low point, per mode, total q (both stores) and d.
"""
from __future__ import annotations

from common import max_duration


def simulate(start_cash, q_total, d, mode, unit_price=18, sell=33, N=50, penalty=20):
    cash = start_cash
    low = cash
    contracts = []  # (submit_tick, end_tick)
    skipped = 0
    last_off = 1 if (mode == "cancel" and d >= 3) else 0
    for c in range(0, N):
        # cancels at endTick-1
        if last_off:
            for (s, e) in list(contracts):
                if e - 1 == c:
                    remaining = d - (c - (s + 1))
                    rc = unit_price * q_total * remaining
                    cash += rc - rc * penalty // 100
                    contracts.remove((s, e))
        contracts = [(s, e) for (s, e) in contracts if e > c]
        t_next = c + 2
        covered = any(s + 1 < t_next <= e - last_off for (s, e) in contracts)
        if not covered and t_next <= N:
            cost = unit_price * q_total * d
            if cost <= cash:
                cash -= cost
                contracts.append((c, c + d))
            else:
                skipped += 1
        low = min(low, cash)
        # tick c+1: deliveries from contracts active at start of tick (start = s+1 < c+1 <= end - last_off ... )
        t = c + 1
        delivered = sum(q_total for (s, e) in contracts if s + 1 < t <= e)
        cash += delivered * sell
    return low, skipped


def min_start_cash(q_total, d, mode, **kw):
    lo, hi = 0, 2_000_000
    while lo < hi:
        mid = (lo + hi) // 2
        if simulate(mid, q_total, d, mode, **kw)[1] == 0:
            hi = mid
        else:
            lo = mid + 1
    return lo


def main():
    print("=== S6  Minimum cash after auction so that no contract is ever skipped (Sandfire 18, sell 33) ===")
    print(f"{'ticks':>5} {'d':>3} {'q total':>7} | {'hold: min cash':>14} | {'cancel: min cash':>16} | first contract cost")
    for N in (30, 50, 100, 200):
        for d in sorted({max_duration(N), 5, 3} & set(range(2, max_duration(N) + 1))):
            for q in (150, 250, 350):
                h = min_start_cash(q, d, "hold", N=N)
                cc = min_start_cash(q, d, "cancel", N=N)
                print(f"{N:>5} {d:>3} {q:>7} | {h:>14} | {cc:>16} | {18*q*d}")
    print("\nWith a 22/unit average supplier price (mixed ladder) multiply by ~22/18 = 1.22.")
    print("=> Need exactly one round of prepayment (q*price*d); after tick 2 revenue (q*33/tick) exceeds")
    print("   renewal outflow, so cash only grows. Bidding in the auction must leave >= q*price*d per store pair.")


if __name__ == "__main__":
    main()
