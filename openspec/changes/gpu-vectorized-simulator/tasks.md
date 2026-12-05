# Tasks

## 1. Baseline and tensor market kernel

- [ ] 1.1 Record CPU baseline throughput for the canonical 20-team engine and PPO rollout.
- [x] 1.2 Implement fixed map tensors and batched demand, stock allocation, sales, revenue, and
  rating update in `bot/training/simulator/torch_market.py`.
- [x] 1.3 Add differential tests for randomized batched market states and deterministic lower-zone
  tie-breaking on CPU and CUDA. (Additional named edge-case fixtures remain part of 2.5.)

## 2. Full tensor environment

- [ ] 2.1 Implement per-environment team/store state and deterministic seeded reset.
- [x] 2.2 Implement fixed-slot contract tensors and tick lifecycle: delivery, queued expiry,
  offered-price/ID activation priority, active expiry, and supplier-capacity release.
- [x] 2.3 Implement contract creation/cancellation actions, refunds, team limits, and explicit slot
  overflow handling.
- [ ] 2.4 Implement timed sequential and zone-parallel auctions, bid cooldown/history, close order,
  affordability fallback, and store qualification.
- [ ] 2.5 Implement vectorized observation encoding, action masks, rewards, net worth, and
  classification; preserve public/private visibility rules.
- [ ] 2.6 Differentially compare every transition and full seeded games with the Python `Engine`;
  require no ownership/money/stock/contract/qualification mismatches and rating error <= 1e-6.

## 3. GPU training integration

- [ ] 3.1 Add a batched rollout collector and select CPU/CUDA by measured end-to-end speed.
- [ ] 3.2 Port or batch all training opponents so no per-agent Python simulation loop blocks CUDA.
- [ ] 3.3 Add configurable batch sizing for 4 GB VRAM and save device, seeds, throughput, reward,
  net-worth, qualification, and simulator version with each checkpoint/run.
- [ ] 3.4 Run CUDA smoke, memory/throughput benchmark at batch sizes 1/8/32/64, and compare with
  CPU reference; commit measured results.

## 4. Strategy training and validation

- [ ] 4.1 Train a varied 20-team league with at least ten opponents and multiple strategic families;
  maximize final net worth while enforcing store acquisition as the minimum qualification condition.
- [ ] 4.2 Evaluate selection and held-out seeds; report per-family means, medians, spread, rank,
  qualification/store rate, and money breakdown.
- [ ] 4.3 Proceed to a small real-server validation only after parity and held-out gates pass; record
  the delta against simulated outcomes.
