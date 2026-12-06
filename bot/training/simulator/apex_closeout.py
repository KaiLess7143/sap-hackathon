"""Apex with a last-tick inventory and contract decision."""
from .apex_bot import ApexBot, _best_price, _customers_for_rating, _willing


class ApexCloseout(ApexBot):
    def act_playing(self, engine):
        if engine.tick + 1 != engine.playing_ticks:
            return super().act_playing(engine)

        team = engine.teams[self.team_id]
        for sid in sorted(team.owned_stores):
            customers = _customers_for_rating(engine, sid)
            shelf = engine.map.stores[sid].shelf_capacity
            inventory_value = engine._min_supplier_price
            contracts = [c for c in team.contracts.values() if c.store_id == sid]
            arriving = {c.id: c.quantity_per_tick for c in contracts
                        if c.status == 'ACTIVE' and c.start_tick is not None
                        and c.start_tick < engine.playing_ticks <= c.end_tick}
            available = engine.store_stock[sid] + sum(arriving.values())

            def settlement(quantity):
                stock = min(shelf, quantity)
                price = _best_price(engine, customers, inventory_value, stock)
                sold = min(stock, _willing(engine, customers, price))
                return stock * inventory_value + (price - inventory_value) * sold, price

            hold_value, price = settlement(available)
            # Bound the number of HTTP requests before the last sale. Contracts
            # extending past the last tick retain their own terminal value.
            best_gain, cancel = 0, None
            for c in contracts:
                if c.status not in ('ACTIVE', 'QUEUED') or c.end_tick != engine.playing_ticks or c.id >= 10**12:
                    continue
                refund = c.cancellation_value(engine.tick, engine.rules.contract_cancel_penalty_percent)
                keep_inventory, alternative_price = settlement(available - arriving.get(c.id, 0))
                gain = refund + keep_inventory - hold_value
                if gain > best_gain:
                    best_gain, cancel = gain, (c.id, alternative_price)
            if cancel and engine.cancel_contract(self.team_id, cancel[0]) is not None:
                price = cancel[1]
            if engine.store_price[sid] != price:
                engine.set_price(self.team_id, sid, price)
