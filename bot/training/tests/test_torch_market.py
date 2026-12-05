"""Differential parity tests for the first tensor market kernel."""
from __future__ import annotations

import random
import unittest

import torch

from bot.training.simulator.engine import Engine, PLAYING
from bot.training.simulator.map_loader import GameMap, Store, Supplier, Zone, load_map
from bot.training.simulator.rules import GameRules
from bot.training.simulator.torch_market import TorchMap, market_step
from bot.training.simulator.torch_contracts import (
    ACTIVE, CANCELLED, EMPTY, EXPIRED, QUEUED, ContractBatch, advance_contract_tick,
    cancel_contracts, sign_contracts,
)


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
        def make_games():
            engines, deliveries = [], []
            # Thirty-two randomized games exercise the batch across a range of states.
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
            return engines, deliveries

        for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
            with self.subTest(device=device):
                engines, deliveries = make_games()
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

    def test_contract_tick_order_matches_python_reference(self):
        game_map = GameMap(
            [Zone(0, "zone", 200, [0, 1])],
            [Store(0, "a", 100, [0]), Store(1, "b", 100, [0])],
            [Supplier(0, "supplier", 20, 10)],
        )
        rules = GameRules(max_contract_duration_fraction=1.0)
        for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
            engine = Engine(game_map, [0, 1], playing_ticks=10, rules=rules)
            engine.phase = PLAYING
            engine.store_owner[:] = [0, 1]
            engine.teams[0].owned_stores = {0}
            engine.teams[1].owned_stores = {1}
            engine.store_price[:] = [1_000_000, 1_000_000]  # no sales; isolate deliveries
            engine.sign_contract(0, 0, 0, 10, 21, 3)
            engine.sign_contract(1, 1, 0, 10, 20, 5)
            for tick in range(1, 7):
                with self.subTest(device=device, tick=tick):
                    records = sorted((c for team in engine.teams.values() for c in team.contracts.values()),
                                     key=lambda c: c.id)
                    contracts = ContractBatch.empty(1, 8, device)
                    for slot, contract in enumerate(records):
                        contracts.ids[0, slot] = contract.id
                        contracts.team_ids[0, slot] = contract.team_id
                        contracts.store_ids[0, slot] = contract.store_id
                        contracts.supplier_ids[0, slot] = contract.supplier_id
                        contracts.quantities[0, slot] = contract.quantity_per_tick
                        contracts.offered_prices[0, slot] = contract.offered_price
                        contracts.submitted_ticks[0, slot] = contract.submitted_tick
                        contracts.durations[0, slot] = contract.duration_ticks
                        contracts.start_ticks[0, slot] = contract.start_tick or 0
                        contracts.end_ticks[0, slot] = contract.end_tick
                        contracts.statuses[0, slot] = {"QUEUED": QUEUED, "ACTIVE": ACTIVE,
                                                       "EXPIRED": EXPIRED, "CANCELLED": CANCELLED,
                                                       "EMPTY": EMPTY}[contract.status]
                    out = advance_contract_tick(
                        contracts, tick,
                        torch.tensor([engine.store_stock], dtype=torch.int64, device=device),
                        torch.tensor([s.shelf_capacity for s in game_map.stores], dtype=torch.int64, device=device),
                        torch.tensor([s.capacity_per_tick for s in game_map.suppliers], dtype=torch.int64, device=device),
                        torch.tensor([engine.supplier_used_capacity], dtype=torch.int64, device=device),
                    )
                    engine.step_tick()
                    self.assertEqual(out["stocks"][0].cpu().tolist(), engine.store_stock)
                    self.assertEqual(out["used_capacity"][0].cpu().tolist(), engine.supplier_used_capacity)
                    gpu_contracts = out["contracts"]
                    for slot, contract in enumerate(records):
                        self.assertEqual(int(gpu_contracts.statuses[0, slot].cpu()),
                                         {"QUEUED": QUEUED, "ACTIVE": ACTIVE,
                                          "EXPIRED": EXPIRED, "CANCELLED": CANCELLED}[contract.status])
                        if contract.start_tick is not None:
                            self.assertEqual(int(gpu_contracts.start_ticks[0, slot].cpu()), contract.start_tick)

    def test_contract_cancel_refunds_and_releases_capacity(self):
        game_map = GameMap(
            [Zone(0, "zone", 200, [0, 1])],
            [Store(0, "a", 100, [0]), Store(1, "b", 100, [0])],
            [Supplier(0, "supplier", 20, 10)],
        )
        rules = GameRules(max_contract_duration_fraction=1.0)
        for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
            engine = Engine(game_map, [0, 1], playing_ticks=10, rules=rules)
            engine.phase = PLAYING
            engine.store_owner[:] = [0, 1]
            engine.teams[0].owned_stores = {0}
            engine.teams[1].owned_stores = {1}
            engine.store_price[:] = [1_000_000, 1_000_000]
            active_id = engine.sign_contract(0, 0, 0, 10, 21, 3)
            queued_id = engine.sign_contract(1, 1, 0, 10, 20, 5)
            engine.step_tick()  # activate the first contract; leave the second queued
            records = sorted((c for team in engine.teams.values() for c in team.contracts.values()),
                             key=lambda c: c.id)
            contracts = ContractBatch.empty(1, 8, device)
            for slot, contract in enumerate(records):
                contracts.ids[0, slot] = contract.id
                contracts.team_ids[0, slot] = contract.team_id
                contracts.store_ids[0, slot] = contract.store_id
                contracts.supplier_ids[0, slot] = contract.supplier_id
                contracts.quantities[0, slot] = contract.quantity_per_tick
                contracts.offered_prices[0, slot] = contract.offered_price
                contracts.submitted_ticks[0, slot] = contract.submitted_tick
                contracts.durations[0, slot] = contract.duration_ticks
                contracts.start_ticks[0, slot] = contract.start_tick or 0
                contracts.end_ticks[0, slot] = contract.end_tick
                contracts.statuses[0, slot] = ACTIVE if contract.status == "ACTIVE" else QUEUED
            mask = torch.tensor([[True, True, False, False, False, False, False, False]],
                                dtype=torch.bool, device=device)
            balances = torch.tensor([[engine.teams[t].balance for t in range(2)]],
                                    dtype=torch.int64, device=device)
            used = torch.tensor([engine.supplier_used_capacity], dtype=torch.int64, device=device)
            expected_refunds = [engine.cancel_contract(0, active_id), engine.cancel_contract(1, queued_id)]
            result = cancel_contracts(contracts, mask, engine.tick, rules.contract_cancel_penalty_percent,
                                      balances, used)
            self.assertEqual(result["refunds"][0, :2].cpu().tolist(), expected_refunds)
            self.assertEqual(result["balances"][0].cpu().tolist(),
                             [engine.teams[t].balance for t in range(2)])
            self.assertEqual(result["used_capacity"][0].cpu().tolist(), engine.supplier_used_capacity)
            self.assertEqual(result["contracts"].statuses[0, :2].cpu().tolist(), [CANCELLED, CANCELLED])

    def test_contract_sign_requests_match_sequential_engine_limits(self):
        game_map = GameMap(
            [Zone(0, "zone", 200, [0, 1])],
            [Store(0, "a", 100, [0]), Store(1, "b", 100, [0])],
            [Supplier(0, "supplier", 20, 100)],
        )
        rules = GameRules(max_contract_duration_fraction=1.0, max_live_contracts_per_team=1)
        for device in ["cpu"] + (["cuda"] if torch.cuda.is_available() else []):
            engine = Engine(game_map, [0, 1], starting_balance=1_000, playing_ticks=10, rules=rules)
            engine.phase = PLAYING
            engine.store_owner[:] = [0, 1]
            engine.teams[0].owned_stores = {0}
            engine.teams[1].owned_stores = {1}
            expected_ids = [
                engine.sign_contract(0, 0, 0, 10, 21, 3),  # accepted, cost 630
                engine.sign_contract(0, 0, 0, 10, 21, 3),  # rejected by live-contract limit
                engine.sign_contract(1, 1, 0, 5, 19, 3),   # rejected below supplier price
                engine.sign_contract(1, 1, 0, 5, 25, 2),   # accepted, cost 250
            ]
            result = sign_contracts(
                ContractBatch.empty(1, 4, device),
                torch.ones((1, 4), dtype=torch.bool, device=device),
                torch.tensor([[0, 0, 1, 1]], dtype=torch.int64, device=device),
                torch.tensor([[0, 0, 1, 1]], dtype=torch.int64, device=device),
                torch.zeros((1, 4), dtype=torch.int64, device=device),
                torch.tensor([[10, 10, 5, 5]], dtype=torch.int64, device=device),
                torch.tensor([[21, 21, 19, 25]], dtype=torch.int64, device=device),
                torch.tensor([[3, 3, 3, 2]], dtype=torch.int64, device=device),
                torch.tensor([[0, 1]], dtype=torch.int64, device=device),
                torch.tensor([20], dtype=torch.int64, device=device),
                torch.tensor([100], dtype=torch.int64, device=device),
                torch.tensor([[1_000, 1_000]], dtype=torch.int64, device=device),
                torch.tensor([1], dtype=torch.int64, device=device), 0,
                engine.max_duration_ticks(), rules.max_contracts_per_team,
                rules.max_live_contracts_per_team,
            )
            accepted = result["accepted_ids"][0].cpu().tolist()
            self.assertEqual(accepted, [1, -1, -1, 2])
            self.assertEqual(accepted, [cid if cid is not None else -1 for cid in expected_ids])
            self.assertEqual(result["balances"][0].cpu().tolist(),
                             [engine.teams[t].balance for t in range(2)])
            self.assertEqual(result["contracts"].statuses[0, :2].cpu().tolist(), [QUEUED, QUEUED])


if __name__ == "__main__":
    unittest.main()
