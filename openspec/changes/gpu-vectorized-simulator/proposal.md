# GPU-vectorized simulator for SpiceRush training

## Why

The current authoritative Python simulator advances one game at a time through Python objects and
loops. `train.py` can put the policy and PPO updates on CUDA, but environment reset, auctions,
contracts, observation encoding, opponent actions, and market ticks still run in Python/CPU. That
leaves the GPU waiting and makes large leagues slow on a four-core machine.

## What changes

Add a batched PyTorch simulator with tensor state for many independent 20-team games. Keep the
existing `Engine` as the rule reference. Move the complete training path in phases: market and
contract transitions, timed auctions, observation/action handling, then rollout collection. Batch
policy inference and avoid per-game host/device copies and `.item()` synchronization in the hot path.

The first implementation slice is an exact batched market transition (`torch_market.py`) that can
run on CUDA and is differentially checked against `Engine.step_tick()`. It establishes the tensor
layout and arithmetic conventions; it is not represented as a complete GPU environment until the
auction, contract, observations, and training integrations are complete.

## Expected outcome

Train and tune diverse agents entirely in the local simulator at higher throughput, preserve the
20-player mixed league and net-worth objective, and use only a small, predeclared number of real
server games after simulated candidates pass parity and qualification gates. No live-server match
is part of this change's implementation or validation.

## Acceptance

- Every implemented tensor transition matches the Python engine on seeded differential cases.
- All money uses signed 64-bit integer tensors; ratings use explicit floating-point tolerance.
- No market state is copied to Python per environment during a GPU batch step.
- The complete rollout can select `cuda` and run many independent games in lockstep.
- Throughput is reported for CPU reference and CUDA at several batch sizes; small batches may use
  CPU when transfer overhead makes it faster.
- Strategy results are evaluated on held-out seeds and varied 20-team lobbies before limited live
  validation.
