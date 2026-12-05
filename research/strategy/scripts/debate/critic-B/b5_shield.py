"""Critic B / test 5: magnitude of the tick-1 shield (price >= R while the shelf is empty)
in doc 03's full-game world, at price 33 and 44, for supply policies that never queue
(nocheap) vs. the herding baseline.  Compare with doc 02 p6 (duopoly, first delivery t=2..6).
Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply" python b5_shield.py
"""
from dataclasses import replace
import b1_supply_at_price as b1
s4 = b1.s4
B = s4.Policy()
CAN = replace(B, mode="cancel", split=True)
for price in (33, 44):
    s4.PRICE = price
    for nm, pol, mo in (("baseline HOLD ladder", B, "ladder"), ("CANCEL+split nocheap", CAN, "nocheap")):
        # me = same policy + t1 shield; rivals = same policy without; paired vs me without shield
        m1, mn1, nw1, _ = b1.compare(replace(pol, t1_trick=True), pol, my_order=mo)
        m0, mn0, nw0, _ = b1.compare(pol, pol, my_order=mo)
        print(f"price {price} {nm:<22}: shield gain {nw1 - nw0:>+7.0f} NW  ({100*(nw1-nw0)/nw0:+.2f}%)")
