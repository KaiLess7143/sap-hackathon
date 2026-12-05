"""Critic B / test 2b: in 'smart' worlds (rivals already split+premium1), is it better to
fight for the 18/19 suppliers or to sidestep to the 22-24 tier? Price 44 and 33.
Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply" python b1b_smart_worlds.py
"""
from dataclasses import replace
import b1_supply_at_price as b1
s4 = b1.s4
B = s4.Policy()
HOLD_SP1 = replace(B, split=True, premium=1)
CAN_SP = replace(B, mode="cancel", split=True)
CAN_SP1 = replace(B, mode="cancel", split=True, premium=1)
for price in (33, 44):
    s4.PRICE = price
    print(f"#### price {price}")
    for rname, rv in (("HOLD+split+prem1", HOLD_SP1), ("CANCEL+split+prem1", CAN_SP1), ("CANCEL+split", CAN_SP)):
        _, _, nwb, soldb = b1.compare(rv, rv)
        print(f"  rivals {rname}: conformist NW {nwb:.0f} sold {soldb:.0f}")
        for nm, pol, mo in (("CANCEL+split+prem1 ladder", CAN_SP1, "ladder"),
                            ("HOLD+split+prem1 ladder", HOLD_SP1, "ladder"),
                            ("CANCEL+split nocheap", CAN_SP, "nocheap"),
                            ("HOLD nocheap", B, "nocheap")):
            m, mn, nw, sold = b1.compare(pol, rv, my_order=mo)
            print(f"    me {nm:<28} dNW {m:>+9.0f} (min {mn:>+8.0f}) NW {nw:>9.0f} sold {sold:>6.0f}")
