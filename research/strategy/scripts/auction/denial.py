"""Q7: is a 2nd store in the SAME zone (denial) worth more than a 2nd store elsewhere?

We own store A in single zone Z (population P). Store B (also only in Z)
comes up. k = rival-owned stores already in Z, q = probability that a rival
buys B if we skip it.
  buy B   : our share of Z = 2/(2+k)          (2nd slot used here)
  skip B  : our share of Z = 1/(1+k+q)  + value V_C of a 2nd store elsewhere
Break-even: V_C* = P*pc*sell*(2/(2+k) - 1/(1+k+q)). Denial wins iff V_C < V_C*.
For comparison we print the value of typical alternatives (monopoly / half of
a 290, 400 zone). The MC check (seq_auction_mc.py, policy "+denial(marginal
value)") shows the denial-aware valuation changes E[NW] by < 2% (noise).

Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python denial.py
"""
from common import c_eff, profit_per_capita_per_tick, max_duration

for T in (50, 200):
    d = min(max_duration(T), 10)
    per_cap = profit_per_capita_per_tick(c_eff(18, d)) * (T - 1)
    print(f"\n### T={T}: profit per capita over the game = {per_cap:,.0f}")
    print("alternatives V_C: monopoly 290 = {:,.0f}; monopoly 220 = {:,.0f}; half of 400 = {:,.0f}; third of 400 = {:,.0f}; half of 290 = {:,.0f}".format(
        290 * per_cap, 220 * per_cap, 200 * per_cap, 400 / 3 * per_cap, 145 * per_cap))
    print("| zone pop P | k rivals already in Z | q (P rival takes B) | break-even V_C* (denial better if alt < this) |")
    print("|---|---|---|---|")
    for P in (450, 400, 290):
        for k in (0, 1, 2):
            for q in (0.5, 0.67, 1.0):
                be = P * per_cap * (2 / (2 + k) - 1 / (1 + k + q))
                print(f"| {P} | {k} | {q} | {be:,.0f} |")
