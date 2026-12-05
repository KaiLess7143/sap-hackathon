"""Measure the batched market kernel, including CUDA synchronization.

Example: ``python -m bot.training.simulator.bench_torch_market --device cuda``
This is a kernel microbenchmark, not a complete-game throughput claim.
"""
from __future__ import annotations

import argparse
import time

import torch

from .map_loader import load_map
from .rules import GameRules
from .torch_market import TorchMap, market_step


def measure(device: torch.device, batch: int, steps: int) -> dict:
    game_map = load_map()
    rules = GameRules()
    tm = TorchMap.from_game_map(game_map, device)
    n_stores, n_teams = len(game_map.stores), 20
    generator = torch.Generator(device=device).manual_seed(751)
    owners = torch.randint(0, n_teams, (batch, n_stores), generator=generator, device=device)
    owners[:, ::5] = -1
    ratings = torch.rand((batch, n_stores), generator=generator, device=device, dtype=torch.float64)
    ratings = ratings * (rules.max_rating - rules.min_rating) + rules.min_rating
    prices = torch.randint(15, 80, (batch, n_stores), generator=generator, device=device)
    stocks = torch.randint(0, 100, (batch, n_stores), generator=generator, device=device)
    balances = torch.full((batch, n_teams), 100_000, dtype=torch.int64, device=device)
    revenues = torch.zeros_like(balances)
    deliveries = torch.full_like(stocks, 5)

    def step():
        nonlocal ratings, stocks, balances, revenues
        out = market_step(tm, rules, owners, ratings, prices, stocks, balances, revenues, deliveries)
        ratings, stocks, balances, revenues = (out["ratings"], out["stocks"],
                                               out["balances"], out["revenues"])

    for _ in range(10):
        step()
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    started = time.perf_counter()
    for _ in range(steps):
        step()
    if device.type == "cuda":
        torch.cuda.synchronize(device)
    elapsed = time.perf_counter() - started
    return {"device": str(device), "batch": batch, "steps": steps,
            "seconds": elapsed, "batch_ticks_per_second": batch * steps / elapsed,
            "ticks_per_second": steps / elapsed}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--batch-sizes", nargs="+", type=int, default=[1, 8, 32, 64])
    parser.add_argument("--steps", type=int, default=100)
    args = parser.parse_args(argv)
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA requested but unavailable")
    device = torch.device(args.device)
    if device.type == "cuda":
        print(f"GPU: {torch.cuda.get_device_name(device)}; VRAM: "
              f"{torch.cuda.get_device_properties(device).total_memory // 2**20} MiB")
    for batch in args.batch_sizes:
        print(measure(device, batch, args.steps))


if __name__ == "__main__":
    main()
