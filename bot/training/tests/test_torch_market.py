"""Differential parity tests for the first tensor market kernel."""
from __future__ import annotations

import random
import unittest

import torch

from bot.training.simulator.engine import Engine, PLAYING
from bot.training.simulator.map_loader import GameMap, Store, Supplier, Zone, load_map
from bot.training.simulator.rules import GameRules
from bot.training.simulator.torch_market import TorchMap, market_step


def _engine(game_map: GameMap, seed: int) -> Engine:
    engine = Engine(game_map, list(range(20)), playing_ticks=20, rng=random.Random(seed))
    engine.phase = PLAYING
    return engine


def _state(engines, device):
    return {
        "owners": torch.tensor([e.store_owner for e in engines], dtype=torch.int64, device=device),
        "ratings": torch.tensor([e.store_rating for e in engines], dtype=torch.float64, device=device),
        "prices": torch.tensor([e.store_price for e in engines], dtype=torch.int64, device=device),
        "stocks": torch.tensor([e.store_stock for e in engines], dtype=torch.int64, device=device),
        "balances": torch.tensor([[e.teams[t].balance for t in range(20)] for e in engines],
                                  dtype=torch.int64, device=device),
        "revenues": torch.tensor([[e.teams[t].total_revenue for t in range(20)] for e in engines],
                                 dtype=torch.int64, device=device),
    }


class TorchMarketTests(unittest.TestCase):
    def test_equal_zone_remainders_use_lower_zone_id(self):
        game_map = GameMap(
            [Zone(0, "west", 1, [0]), Zone(1, "east", 1, [0])],
            [Store(0, "shared", 100, [0, 1])],
            [Supplier(0, "supplier", 20, 100)],
        )
        rules = GameRules()
        engine = _engine(game_map, 1)
        engine.store_owner[0] = 0
        engine.teams[0].owned_stores = {0}
        engine.store_price[0] = 30
        engine.store_stock[0] = 1
        state = _state([engine], "cpu")
        out = market_step(TorchMap.from_game_map(game_map), rules, **state)
        self.assertEqual(out["sold"][0, 0].tolist(), [1, 0])

    def test_batched_transition_matches_python_reference(self):
        game_map, rules = load_map(), GameRules()
        engines = []
        deliveries = []
        # Thirty-two independently randomized games exercise one tensor batch
        # and catch ownership/rounding/remainder mistakes across varied states.
        for seed in range(32):
            rng = random.Random(seed + 700)
            engine = _engine(game_map, seed)
            for sid in range(len(game_map.stores)):
                # Leave some stores unowned; occupied stores span several teams.
                owner = -1 if rng.random() < 0.30 else rng.randrange(8)
                engine.store_owner[sid] = owner
                if owner >= 0:
                    engine.teams[owner].owned_stores.add(sid)
                engine.store_rating[sid] = rng.uniform(rules.min_rating, rules.max_rating)
                engine.store_price[sid] = rng.randrange(8, 90)
                engine.store_stock[sid] = rng.randrange(game_map.stores[sid].shelf_capacity + 1)
            engines.append(engine)
            deliveries.append([rng.randrange(12) for _ in game_map.stores])

        for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
            with self.subTest(device=device):
                state = _state(engines, device)
                delivery_tensor = torch.tensor(deliveries, dtype=torch.int64, device=device)
                out = market_step(TorchMap.from_game_map(game_map, device), rules,
                                  **state, deliveries=delivery_tensor)
                for i, engine in enumerate(engines):
                    engine.store_stock = [min(shelf, stock + delivery)
                                          for shelf, stock, delivery in zip(
                                              (s.shelf_capacity for s in game_map.stores),
                                              engine.store_stock, deliveries[i])]
                    engine.step_tick()
                    self.assertEqual(out["stocks"][i].cpu().tolist(), engine.store_stock)
                    self.assertEqual(out["balances"][i].cpu().tolist(),
                                     [engine.teams[t].balance for t in range(20)])
                    self.assertEqual(out["revenues"][i].cpu().tolist(),
                                     [engine.teams[t].total_revenue for t in range(20)])
                    torch.testing.assert_close(
                        out["ratings"][i].cpu(), torch.tensor(engine.store_rating, dtype=torch.float64),
                        rtol=0.0, atol=1e-6,
                    )


if __name__ == "__main__":
    unittest.main()
