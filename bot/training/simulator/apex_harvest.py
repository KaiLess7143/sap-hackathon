"""Apex variant that prices for remaining inventory value earlier in long games."""
import math

from .apex_bot import ApexBot, _best_price


class ApexHarvest(ApexBot):
    def _choose_price(self, engine, sid, customers, unit_cost, available, inc_active=0):
        if engine.playing_ticks <= 180 or engine.tick < 0.8 * engine.playing_ticks:
            return super()._choose_price(engine, sid, customers, unit_cost, available, inc_active)
        shelf = engine.map.stores[sid].shelf_capacity
        # New stock costs the effective wholesale price. Stock already on the
        # shelf contributes listed wholesale value to the final score.
        target = _best_price(engine, customers, unit_cost, shelf)
        if available <= 0:
            return math.ceil(engine._reservation_price), target
        chosen = _best_price(engine, customers, unit_cost, min(available, shelf))
        return chosen, target
