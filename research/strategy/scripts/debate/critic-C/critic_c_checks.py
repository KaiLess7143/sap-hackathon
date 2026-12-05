"""Critic C - quick numeric checks (stdlib only, no server, no sim-ref).

1. Manual line 205-207 example: does the published refund exceed the value of the
   deliveries actually remaining?  (=> the over-count is *documented*, not hidden)
2. Multi-round DNQ compounding: combined standings use the WORST classification across
   3 rounds (GAME_MANUAL "FINISHED"), so P(DNQ in >=1 round) = 1-(1-p)^3.
3. Scarcity check for ~20 houses (competitor deck slide 1) vs Default map (24 stores, cap 2).
4. Snipe margin: first-round clock-offset bias from OPEN broadcast delay (doc 04: ~257 ms).
5. Refund formula probe: what balance delta a bot should expect on its first cancel,
   for both the current formula and a plausible "patched" (endTick-based) one.
"""
import math


def refund_current(price, qty, dur, start, now, pen=20):
    rem_ticks = dur if start is None else max(0, dur - (now - start))
    rem = price * qty * rem_ticks
    return rem - rem * pen // 100


def refund_patched(price, qty, dur, submit, start, now, pen=20):
    end = submit + dur
    rem_ticks = max(0, end - now)
    rem = price * qty * rem_ticks
    return rem - rem * pen // 100


print("== 1. Manual example (submit after tick 10, start 11, cancel after tick 13)")
submit, start, now, dur, q, p = 10, 11, 13, 5, 10, 50
r = refund_current(p, q, dur, start, now)
remaining_deliveries = (submit + dur) - now          # ticks 14,15
value_remaining = remaining_deliveries * q * p
print(f"   published refund = {r}; remaining deliveries = {remaining_deliveries} "
      f"worth {value_remaining} at cost -> refund/value = {r/value_remaining:.2f}")
print("   => manual itself shows refund (1200) > cost of what is left (1000): over-count is documented.")

print("\n== 2. P(DNQ in at least one of 3 rounds)")
for pr in (0.01, 0.02, 0.03, 0.05, 0.10, 0.38):
    print(f"   per-round DNQ {pr:5.0%} -> P(>=1 of 3) = {1-(1-pr)**3:6.1%}")

print("\n== 3. Store scarcity, Default map (24 stores, max 2/team)")
for teams in (8, 12, 16, 20, 24, 30):
    demand_slots = 2 * teams
    min_dnq = max(0, teams - 24)
    print(f"   teams={teams:2d}: slots wanted={demand_slots:2d} vs 24 stores; "
          f"teams with 2 stores at most={max(0, 24-teams):2d}; forced DNQ>={min_dnq}")

print("\n== 4. First-round offset bias")
for delay_ms in (0, 120, 257):
    print(f"   OPEN arrives {delay_ms} ms late -> offset estimate biased by up to {delay_ms} ms;"
          f" snipe margin must be >= RTT + {delay_ms} ms unless offset is taken as min over samples")

print("\n== 5. First-cancel probe (cancel at endTick-1, D=5, q=100, price 19, 1 tick queued)")
submit, start, dur = 20, 21, 5
now = submit + dur - 1
cur = refund_current(19, 100, dur, start, now)
pat = refund_patched(19, 100, dur, submit, start, now)
print(f"   current formula -> {cur}; endTick-based patch -> {pat}; difference {cur-pat}")
print("   Guard: if observed delta == patched value, switch cycling OFF (hold to expiry).")
for pen in (10, 20, 30, 50):
    hold = dur / (dur - 1)
    k = dur - 2
    cyc = (k + pen / 100 * 2) / k   # cost per delivered unit, x price (doc 03 formula)
    print(f"   penalty {pen:2d}%: hold {hold:.3f} vs cycle {cyc:.3f} -> "
          f"{'CYCLE' if cyc < hold else 'HOLD'}")
