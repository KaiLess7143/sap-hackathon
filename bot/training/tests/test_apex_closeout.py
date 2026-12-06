import unittest
from unittest.mock import patch

from bot.training.simulator.apex_closeout import ApexCloseout
from bot.training.simulator.engine import Contract, Engine, PLAYING
from bot.training.simulator.map_loader import GameMap, Store, Supplier, Zone


class CloseoutTests(unittest.TestCase):
    def position(self, stock):
        game_map = GameMap([Zone(0, 'zone', 100, [0])], [Store(0, 'store', 100, [0])],
                           [Supplier(0, 'supplier', 20, 200)])
        game = Engine(game_map, [0], playing_ticks=500)
        game.phase, game.tick = PLAYING, 499
        game.teams[0].owned_stores.add(0)
        game.store_owner[0], game.store_stock[0] = 0, stock
        game.teams[0].contracts[1] = Contract(1, 0, 0, 0, 10, 20, 10, 490, 'ACTIVE', 491, 500)
        game.supplier_used_capacity[0] = 10
        return game

    def test_decision_matches_both_choices_and_all_prices_in_engine(self):
        for stock in (0, 95, 100):
            attainable = []
            for cancel in (False, True):
                for price in range(1, 61):
                    game = self.position(stock)
                    if cancel:
                        game.cancel_contract(0, 1)
                    game.set_price(0, 0, price)
                    game.step_tick()
                    attainable.append(game.net_worth(0))
            game = self.position(stock)
            ApexCloseout(0).act_playing(game)
            game.step_tick()
            self.assertEqual(game.net_worth(0), max(attainable))

    def test_failed_cancel_keeps_original_delivery_in_price(self):
        game = self.position(40)
        game.teams[0].contracts[1].offered_price = 100
        with patch.object(game, 'cancel_contract', return_value=None) as cancel:
            ApexCloseout(0).act_playing(game)
            cancel.assert_called_once()
        game.step_tick()
        alternatives = []
        for price in range(1, 61):
            alternative = self.position(40)
            alternative.set_price(0, 0, price)
            alternative.step_tick()
            alternatives.append(alternative.net_worth(0))
        self.assertEqual(game.net_worth(0), max(alternatives))
