"""Batched CUDA PLAYING transitions and a differential throughput probe.

Auction scheduling and contract queue ordering remain on the calibrated CPU
Engine. Economic selling/rating transitions are evaluated as a batch on CUDA.
This module is deliberately opt-in; it does not change the trainer or live bot.
"""
from __future__ import annotations

import argparse
import json
import random
import time
from typing import Sequence

import torch
import numpy as np

from .engine import AUCTION, FINISHED, PLAYING, Contract, Engine
from .map_loader import GameMap, load_map
from .rules import GameRules


class CudaBatchGameplay:
    """Advance same-map PLAYING engines by one tick using a CUDA batch.

    Each input Engine must already have all player actions for the current
    tick applied. CPU contract delivery/queue ordering is retained verbatim;
    shopping allocation, revenue, and rating transitions run on CUDA. The
    mutated engines can be compared or passed to existing observation code.
    CUDA is mandatory when requested: this class never falls back to CPU.
    """

    def __init__(self, device: str = "cuda"):
        self.device = torch.device(device)
        if self.device.type == "cuda" and not torch.cuda.is_available():
            raise RuntimeError(f"CUDA requested ({self.device}) but PyTorch cannot access it")
        if self.device.type == "cuda" and self.device.index is not None:
            if self.device.index >= torch.cuda.device_count():
                raise RuntimeError(f"CUDA device index {self.device.index} is unavailable")
        self._engine_token = None
        self._state_tensors: dict[str, torch.Tensor] = {}
        self._state_snapshots: dict[str, tuple] = {}
        self._map_token = None
        self._map_tensors: dict[str, torch.Tensor] = {}

    @staticmethod
    def _freeze(value):
        if isinstance(value, (list, tuple)):
            return tuple(CudaBatchGameplay._freeze(item) for item in value)
        return value

    def _state_tensor(self, name: str, values, dtype: torch.dtype) -> torch.Tensor:
        snapshot = self._freeze(values)
        if self._state_snapshots.get(name) != snapshot:
            self._state_tensors[name] = torch.tensor(values, dtype=dtype, device=self.device)
            self._state_snapshots[name] = snapshot
        return self._state_tensors[name]

    def _remember_state(self, name: str, values) -> None:
        self._state_snapshots[name] = self._freeze(values)

    def _map_tensor(self, name: str, value, dtype: torch.dtype) -> torch.Tensor:
        if name not in self._map_tensors:
            self._map_tensors[name] = torch.tensor(value, dtype=dtype, device=self.device)
        return self._map_tensors[name]

    @staticmethod
    def _map_signature(game_map: GameMap) -> tuple:
        return (
            tuple((z.id, z.population, tuple(z.store_ids)) for z in game_map.zones),
            tuple((s.id, s.shelf_capacity, tuple(s.zone_ids)) for s in game_map.stores),
            tuple((s.id, s.price_per_unit, s.capacity_per_tick) for s in game_map.suppliers),
        )

    def step(self, engines: Sequence[Engine]) -> None:
        """Advance one PLAYING tick for a batch, mutating every engine in place."""
        engines = list(engines)
        if not engines:
            raise ValueError("CUDA batch must contain at least one Engine")
        first = engines[0]
        if first.phase != PLAYING:
            raise ValueError("CUDA gameplay accepts PLAYING engines only; auction stays on CPU")
        signature = self._map_signature(first.map)
        team_ids = tuple(first.teams)
        reference_rules = first.rules
        reference_ticks = first.playing_ticks
        for game_index, engine in enumerate(engines):
            if engine.phase != PLAYING:
                raise ValueError(f"game {game_index} is {engine.phase}, expected PLAYING")
            if self._map_signature(engine.map) != signature:
                raise ValueError("one CUDA batch must use an identical map; group map variants separately")
            if tuple(engine.teams) != team_ids:
                raise ValueError("all games in a CUDA batch must have the same ordered team IDs")
            if engine.rules != reference_rules:
                raise ValueError("all games in a CUDA batch must use identical GameRules")
            if engine.playing_ticks != reference_ticks:
                raise ValueError("all games in a CUDA batch must use identical playing_ticks")
            if engine.tick >= engine.playing_ticks:
                raise ValueError(f"game {game_index} has no remaining playing ticks")

        engine_token = tuple(id(e) for e in engines)
        if engine_token != self._engine_token:
            self._engine_token = engine_token
            self._state_tensors.clear()
            self._state_snapshots.clear()
        if signature != self._map_token:
            self._map_token = signature
            self._map_tensors.clear()

        self._advance_contracts(engines)
        self._shop_and_rate(engines)

    @staticmethod
    def _advance_contracts(engines: Sequence[Engine]) -> None:
        """CPU-exact delivery/activation/expiry ordering from Engine.step_tick."""
        for engine in engines:
            engine.tick += 1
            for team in engine.teams.values():
                for contract in team.contracts.values():
                    if (contract.status == "ACTIVE" and contract.start_tick is not None
                            and contract.start_tick < engine.tick <= contract.end_tick):
                        free = engine.map.stores[contract.store_id].shelf_capacity - engine.store_stock[contract.store_id]
                        engine.store_stock[contract.store_id] += max(0, min(contract.quantity_per_tick, free))

            contracts = sorted(
                (c for team in engine.teams.values() for c in team.contracts.values()),
                key=lambda c: c.id,
            )
            for contract in contracts:
                if contract.status == "QUEUED" and engine.tick >= contract.end_tick:
                    contract.status = "EXPIRED"
            queued = sorted(
                (c for c in contracts if c.status == "QUEUED"),
                key=lambda c: -c.offered_price,
            )
            for contract in queued:  # Python's stable sort preserves ID order for ties.
                supplier = engine.map.suppliers[contract.supplier_id]
                free = supplier.capacity_per_tick - engine.supplier_used_capacity[contract.supplier_id]
                if contract.quantity_per_tick <= free:
                    contract.status = "ACTIVE"
                    contract.start_tick = engine.tick
                    engine.supplier_used_capacity[contract.supplier_id] += contract.quantity_per_tick
            for contract in contracts:
                if contract.status == "ACTIVE" and engine.tick >= contract.end_tick:
                    contract.status = "EXPIRED"
                    engine.supplier_used_capacity[contract.supplier_id] -= contract.quantity_per_tick

    def _shop_and_rate(self, engines: Sequence[Engine]) -> None:
        """Vectorized customer allocation, shared-stock split, and re-rating."""
        device = self.device
        game_map = engines[0].map
        rules = engines[0].rules
        batch, teams = len(engines), len(engines[0].teams)
        stores, zones = len(game_map.stores), len(game_map.zones)

        owner_values = [e.store_owner for e in engines]
        rating_values = [e.store_rating for e in engines]
        price_values = [e.store_price for e in engines]
        stock_values = [e.store_stock for e in engines]
        balance_values = [[e.teams[tid].balance for tid in e.teams] for e in engines]
        revenue_values = [[e.teams[tid].total_revenue for tid in e.teams] for e in engines]
        owner = self._state_tensor("owner", owner_values, torch.int64)
        rating = self._state_tensor("rating", rating_values, torch.float64)
        price = self._state_tensor("price", price_values, torch.int64)
        stock = self._state_tensor("stock", stock_values, torch.int64)
        balances = self._state_tensor("balances", balance_values, torch.int64)
        revenues = self._state_tensor("revenues", revenue_values, torch.int64)
        # Dense [store, zone] topology keeps the per-tick launch count small.
        adjacency_values = [[zid in store.zone_ids for zid in range(zones)] for store in game_map.stores]
        adjacency = self._map_tensor("adjacency", adjacency_values, torch.bool)
        reservation = rules.demand_elasticity_k * game_map.avg_wholesale_cost

        owned = owner >= 0
        zone_store = adjacency.T.unsqueeze(0)
        # The matrix product reduces fixed topology with only two GPU kernels.
        total_rating = torch.matmul(rating * owned.to(torch.float64), adjacency.to(torch.float64))
        population = self._map_tensor("population", [z.population for z in game_map.zones], torch.float64)
        customer_estimate = population[None, :, None] * rating[:, None, :] / total_rating.clamp(min=1e-300)[:, :, None]
        customers = torch.floor(customer_estimate + 0.5).to(torch.int64)
        customers = torch.where(zone_store & owned[:, None, :], customers, 0)
        max_demand = torch.floor(customers.to(torch.float64) * rules.demand_per_customer + 0.5).to(torch.int64)
        price_fraction = torch.where(
            price > 0,
            (1.0 - price.to(torch.float64) / reservation).clamp(min=0.0),
            1.0,
        )
        willing_zs = torch.floor(max_demand.to(torch.float64) * price_fraction[:, None, :] + 0.5).to(torch.int64)
        willing_zs = torch.where(zone_store & owned[:, None, :], willing_zs, 0)
        zone_willing = willing_zs.transpose(1, 2).contiguous()  # [batch, store, zone]

        willing_total = zone_willing.sum(dim=2)
        available = torch.minimum(stock.clamp(min=0), willing_total)
        safe_total = willing_total.clamp(min=1)
        numerators = available[:, :, None] * zone_willing
        base = numerators // safe_total[:, :, None]
        remainder = torch.where(adjacency[None, :, :], numerators % safe_total[:, :, None], -1)
        # Rank pairwise instead of sorting twice per store. Equal remainders
        # follow the lower zone ID, as in the CPU largest-remainder rule.
        zone_ids = torch.arange(zones, device=device)
        rem_i = remainder.unsqueeze(-1)
        rem_j = remainder.unsqueeze(-2)
        lower_id = zone_ids.view(1, 1, 1, zones) < zone_ids.view(1, 1, zones, 1)
        ahead = (rem_j > rem_i) | ((rem_j == rem_i) & lower_id)
        ranks = (ahead & (rem_j >= 0)).sum(dim=-1)
        left = (available - base.sum(dim=2)).clamp(min=0)
        allocation = base + (ranks < left[:, :, None]).to(torch.int64) * adjacency[None, :, :]
        sold = torch.minimum(zone_willing, allocation)
        sold_by_store = sold.sum(dim=2)

        # Batched team revenue; unowned stores scatter into masked team 0 as 0.
        sale_value = sold_by_store * price
        sale_value = torch.where(owned, sale_value, 0)
        balances.scatter_add_(1, owner.clamp(min=0), sale_value)
        revenues.scatter_add_(1, owner.clamp(min=0), sale_value)
        stock = torch.where(owned, stock - sold_by_store, stock)

        # One device-to-host synchronization per batch, then write states back.
        stock_h = stock.cpu().tolist()
        balances_h = balances.cpu().tolist()
        revenues_h = revenues.cpu().tolist()
        willing_h = zone_willing.cpu().numpy()
        sold_h = sold.cpu().numpy()
        prices_h = np.asarray(price_values, dtype=np.int64)
        owners_h = np.asarray(owner_values, dtype=np.int64)
        ratings_h = np.asarray(rating_values, dtype=np.float64)
        supplier_use_h = [e.supplier_used_capacity[:] for e in engines]
        zone_average = np.zeros((batch, zones), dtype=np.float64)
        for zone in game_map.zones:
            value = np.zeros(batch, dtype=np.int64)
            units = np.zeros(batch, dtype=np.int64)
            sellers = np.zeros(batch, dtype=np.int64)
            for sid in zone.store_ids:
                sold_units = sold_h[:, sid, zone.id]
                value += sold_units * prices_h[:, sid]
                units += sold_units
                sellers += sold_units > 0
            valid = (units > 0) & (sellers >= 2)
            zone_average[valid, zone.id] = value[valid] / units[valid]

        next_rating = ratings_h.copy()
        for store in game_map.stores:
            sid = store.id
            eligible = owners_h[:, sid] >= 0
            if not np.any(eligible):
                continue
            willing_total = np.zeros(batch, dtype=np.int64)
            sold_total = np.zeros(batch, dtype=np.int64)
            for zid in store.zone_ids:
                willing_total += willing_h[:, sid, zid]
                sold_total += sold_h[:, sid, zid]
            gap = sold_total / np.maximum(willing_total, 1) - rules.fulfillment_target
            scale = np.where(gap >= 0, rules.fulfillment_reward_scale, rules.stockout_penalty_scale)
            fulfillment = np.where(willing_total > 0, gap * scale, 0.0)
            price_adjustment = np.zeros(batch, dtype=np.float64)
            for zid in store.zone_ids:
                avg = zone_average[:, zid]
                units = sold_h[:, sid, zid]
                mask = (avg > 0) & (units > 0) & (sold_total > 0)
                delta = (avg - prices_h[:, sid]) / np.where(avg > 0, avg, 1.0) * rules.rating_delta_scale
                price_adjustment += np.where(mask, units / np.maximum(sold_total, 1) * delta, 0.0)
            next_rating[eligible, sid] = np.clip(
                next_rating[eligible, sid] + fulfillment[eligible] + price_adjustment[eligible],
                rules.min_rating, rules.max_rating,
            )

        for b, engine in enumerate(engines):
            engine.store_stock = stock_h[b]
            for i, tid in enumerate(engine.teams):
                engine.teams[tid].balance = int(balances_h[b][i])
                engine.teams[tid].total_revenue = int(revenues_h[b][i])

            engine.store_rating = next_rating[b].tolist()
            engine.public_memory.observe_tick(engine.teams, game_map.suppliers, supplier_use_h[b])
            if engine.tick >= engine.playing_ticks:
                engine.phase = FINISHED

        # Retain tensors whose CPU mirrors still match. Only contract-delivered
        # stock and exact CPU-computed ratings need re-upload on the next step;
        # stable topology and unchanged prices/owners/balances stay resident.
        self._remember_state("owner", owner_values)
        self._remember_state("price", price_values)
        self._state_tensors["stock"] = stock
        self._remember_state("stock", stock_h)
        self._remember_state("balances", balances_h)
        self._remember_state("revenues", revenues_h)
        # Rating was recomputed on CPU for reference-compatible semantics;
        # force just this compact state vector to be uploaded next tick.
        self._state_snapshots.pop("rating", None)


def _new_benchmark_engine(game_map: GameMap, seed: int, playing_ticks: int = 500) -> Engine:
    """Deterministic legal-looking 20-team PLAYING state for transition tests."""
    rng = random.Random(seed)
    team_ids = list(range(20))
    engine = Engine(game_map, team_ids, playing_ticks=playing_ticks, rng=rng,
                    auction_order=list(range(len(game_map.stores))))
    engine.phase = PLAYING
    engine.tick = 0
    engine.store_owner = [-1] * len(game_map.stores)
    engine.store_stock = [0] * len(game_map.stores)
    engine.store_price = [0] * len(game_map.stores)
    engine.store_rating = [engine.rules.initial_rating] * len(game_map.stores)
    engine.supplier_used_capacity = [0] * len(game_map.suppliers)
    for tid, team in engine.teams.items():
        team.balance = engine.starting_balance
        team.total_revenue = 0
        team.owned_stores.clear()
        team.contracts.clear()

    owned = min(20, len(game_map.stores))
    for sid in range(owned):
        tid = sid
        engine.store_owner[sid] = tid
        engine.teams[tid].owned_stores.add(sid)
        engine.store_price[sid] = 38 + (sid * 7 + seed) % 12
        engine.store_stock[sid] = (sid * 13 + seed) % 35
        supplier_id = sid % len(game_map.suppliers)
        supplier = game_map.suppliers[supplier_id]
        team = engine.teams[tid]
        # Keep aggregate commitments below each supplier's capacity.
        qty = max(1, min(12, supplier.capacity_per_tick // (owned // len(game_map.suppliers) + 2)))
        duration = min(50, engine.max_duration_ticks())
        qty = min(qty, team.balance // max(1, supplier.price_per_unit * duration))
        if qty:
            cost = supplier.price_per_unit * qty * duration
            team.balance -= cost
            contract = Contract(
                id=engine._next_contract_id, team_id=tid, supplier_id=supplier_id,
                store_id=sid, quantity_per_tick=qty, offered_price=supplier.price_per_unit,
                duration_ticks=duration, submitted_tick=0, status="ACTIVE", start_tick=0,
                end_tick=duration,
            )
            engine._next_contract_id += 1
            team.contracts[contract.id] = contract
            engine.supplier_used_capacity[supplier_id] += qty
    return engine


def _assert_same(cpu: Engine, accelerated: Engine, game_index: int, tick: int) -> None:
    fields = ("tick", "phase", "store_owner", "store_price", "store_stock",
              "supplier_used_capacity")
    for name in fields:
        left, right = getattr(cpu, name), getattr(accelerated, name)
        if left != right:
            raise AssertionError(f"game {game_index} tick {tick}: {name} differs: {left!r} != {right!r}")
    for tid in cpu.teams:
        a, b = cpu.teams[tid], accelerated.teams[tid]
        if (a.balance, a.total_revenue, a.owned_stores, a.disqualified) != (
                b.balance, b.total_revenue, b.owned_stores, b.disqualified):
            raise AssertionError(f"game {game_index} tick {tick}: team {tid} state differs: "
                                 f"{(a.balance, a.total_revenue)!r} != {(b.balance, b.total_revenue)!r}")
        ca = [(c.id, c.status, c.start_tick, c.end_tick) for c in a.contracts.values()]
        cb = [(c.id, c.status, c.start_tick, c.end_tick) for c in b.contracts.values()]
        if ca != cb:
            raise AssertionError(f"game {game_index} tick {tick}: team {tid} contracts differ")
    for tid in cpu.teams:
        if cpu.net_worth(tid) != accelerated.net_worth(tid):
            raise AssertionError(f"game {game_index} tick {tick}: team {tid} net worth differs")
    if cpu.store_rating != accelerated.store_rating:
        raise AssertionError(f"game {game_index} tick {tick}: store ratings differ")


def run_benchmark(batch_size: int = 16, ticks: int = 500, seed: int = 20261206,
                  device: str = "cuda") -> dict:
    """Run identical initialized games on CPU and CUDA, checking every tick."""
    if batch_size <= 0 or ticks <= 0:
        raise ValueError("batch_size and ticks must be positive")
    game_map = load_map()
    cpu_engines = [_new_benchmark_engine(game_map, seed + i, ticks) for i in range(batch_size)]
    cuda_engines = [_new_benchmark_engine(game_map, seed + i, ticks) for i in range(batch_size)]
    accelerator = CudaBatchGameplay(device)

    if accelerator.device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(accelerator.device)
        torch.cuda.synchronize(accelerator.device)
    cpu_seconds = 0.0
    cuda_seconds = 0.0
    for tick in range(ticks):
        cpu_start = time.perf_counter()
        for engine in cpu_engines:
            engine.step_tick()
        cpu_seconds += time.perf_counter() - cpu_start

        cuda_start = time.perf_counter()
        accelerator.step(cuda_engines)
        if accelerator.device.type == "cuda":
            torch.cuda.synchronize(accelerator.device)
        cuda_seconds += time.perf_counter() - cuda_start
        for game_index, (cpu, gpu) in enumerate(zip(cpu_engines, cuda_engines)):
            _assert_same(cpu, gpu, game_index, tick + 1)
    if accelerator.device.type == "cuda":
        peak_memory = torch.cuda.max_memory_allocated(accelerator.device)
    else:
        peak_memory = None

    scores = [sorted(e.net_worth(tid) for tid in e.teams) for e in cuda_engines]
    report = {
        "device": str(accelerator.device), "batch_size": batch_size, "teams_per_game": 20,
        "ticks": ticks, "seed": seed, "games": batch_size,
        "cpu_transition_seconds": round(cpu_seconds, 4),
        "cuda_transition_seconds_including_state_sync": round(cuda_seconds, 4),
        "cpu_game_ticks_per_second": round(batch_size * ticks / cpu_seconds, 2),
        "cuda_game_ticks_per_second_including_sync": round(batch_size * ticks / cuda_seconds, 2),
        "speedup": round(cpu_seconds / cuda_seconds, 3),
        "peak_cuda_bytes": peak_memory,
        "parity": "exact after every tick",
        "mean_winning_net_worth": round(sum(x[-1] for x in scores) / len(scores), 2),
        "mean_minimum_net_worth": round(sum(x[0] for x in scores) / len(scores), 2),
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--ticks", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    print(json.dumps(run_benchmark(args.batch_size, args.ticks, args.seed, args.device), indent=2))


if __name__ == "__main__":
    main()
