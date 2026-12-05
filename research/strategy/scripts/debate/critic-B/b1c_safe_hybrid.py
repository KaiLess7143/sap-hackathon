"""Critic B / test 2c: hybrid supplier rule -- use 18/19 (with premium 1) only while their
visible free capacity >= thr units, else the 22-24 tier.  Price 44, several rival worlds.
Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply" python b1c_safe_hybrid.py
"""
from dataclasses import replace
import b1_supply_at_price as b1
s4 = b1.s4
B = s4.Policy()
HOLD_SP1 = replace(B, split=True, premium=1)
CAN_SP = replace(B, mode="cancel", split=True)
CAN_SP1 = replace(B, mode="cancel", split=True, premium=1)
s4.PRICE = 44
for rname, rv, ro in (("baseline ladder", B, "ladder"), ("baseline idorder", B, "idorder"), ("baseline random", B, "random"),
                      ("HOLD+split+prem1", HOLD_SP1, "ladder"), ("CANCEL+split+prem1", CAN_SP1, "ladder")):
    print(f"rivals {rname}")
    for nm, pol, mo in (("CANCEL+split nocheap", CAN_SP, "nocheap"),
                        ("CANCEL+split+prem1 safe300", CAN_SP1, "safe300"),
                        ("CANCEL+split+prem1 safe500", CAN_SP1, "safe500"),
                        ("CANCEL+split+prem1 ladder", CAN_SP1, "ladder")):
        m, mn, nw, sold = b1.compare(pol, rv, rival_order=ro, my_order=mo)
        print(f"   me {nm:<28} dNW {m:>+9.0f} (min {mn:>+8.0f}) NW {nw:>9.0f} sold {sold:>6.0f}")
