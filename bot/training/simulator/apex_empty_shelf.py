"""Experimental price shield for an empty shelf with no next-tick delivery."""
import math

from .apex_closeout import ApexCloseout


class ApexEmptyShelf(ApexCloseout):
    def _choose_price(self, engine, sid, customers, unit_cost, available, inc_active=0):
        price, supply_target = super()._choose_price(engine, sid, customers, unit_cost, available, inc_active)
        if available == 0:
            price = math.ceil(engine._reservation_price)
        return price, supply_target
