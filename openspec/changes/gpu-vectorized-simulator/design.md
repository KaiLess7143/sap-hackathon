# Design: GPU-vectorized SpiceRush simulation

## Current path

`PPOConfig.device` and `train.py` already place the policy and optimizer on CUDA when available.
However, `collect_rollout()` still resets a Python `SpiceRushEnv` list, calls each environment's
`step()` sequentially, and materializes Python observations/actions. Each `SpiceRushEnv` owns a
regular `Engine` with dicts/dataclasses. The Python game engine remains the trusted implementation
for exact rule behavior and real-server differential work.

## Target architecture

`TorchBatchEnv` owns fixed-shape tensors with leading dimension `B` (independent games):

- map constants: store-zone incidence, populations, shelf sizes, supplier prices/capacities;
- team state: int64 balance/revenue, qualification/disqualification, owned-store mask;
- market state: owner, rating, price, stock per store;
- auction state: phase, virtual time, open rounds, cooldowns, accepted bid ladders and winner;
- contract state: fixed-capacity slots for status, supplier/store/team, quantity, offered price,
  start/end ticks, and contract IDs; overflow is explicit and must never silently truncate;
- RNG state: independent deterministic generator/seed per environment.

All game state stays on one selected device. State shapes are fixed by the validated map and rules;
maps outside declared capacities fail at construction. The 4 GB local GPU uses configurable small
environment batches and reuses allocations. The implementation must not assume a 40 GB device.

### Phase execution

1. **Market kernel (first slice):** vectorized Java rounding; zone demand; per-store willingness;
   largest-remainder stock allocation with lower zone ID breaking ties; sales/revenue scatter; and
   rating updates. Inputs and outputs are batched tensors. Active-contract delivery is passed as a
   delivery tensor in this slice; lifecycle/capacity reservation is a later task.
2. **Contracts:** fixed slots represent ACTIVE/QUEUED/EXPIRED/CANCELLED. For each tick, apply the
   Python engine's order: active delivery, queued expiry, offered-price priority activation, active
   expiry/capacity release, then market. Preserve integer refunds and all lifetime/live limits.
3. **Auctions:** vectorize virtual 500 ms decision windows, 10 s deadlines, cooldowns, sequential and
   zone-parallel batches, accepted bid history, close ordering, cash fallback, and store caps. Keep
   per-environment request arrival order explicit for deterministic replay.
4. **Observation and actions:** build policy inputs from tensors in batch and apply masked batched
   actions without `.item()` or device round-trips. Preserve public/private information boundaries.
5. **Training integration:** add a batch rollout collector for `TorchBatchEnv`; retain current
   `SpiceRushEnv` path as a selectable reference and fallback. Store seed, rules, map hash, device,
   simulator revision, episode count, throughput, qualification, no-store rate, and net worth in
   each run record.

## Fidelity and determinism

- Python `Engine` is the differential oracle; do not duplicate expected values as a second source of
  truth.
- Use `int64` for money, sales, stock, bids, and counts. Use `floor(x + 0.5)` for Java
  `Math.round` on nonnegative values. Use explicit stable sort/rank tie rules for zone allocation,
  bid close order, and queued contracts.
- Ratings remain float64 in parity tests, with a declared `1e-6` tolerance. If float32 is later
  benchmarked, it must independently pass long-episode drift tests before it is selectable.
- Use independent per-game seeds and save them. GPU kernels need deterministic behavior under the
  selected PyTorch deterministic settings; any nondeterministic operation must be identified and
  excluded from exact parity comparisons.
- Compare Python and tensor state after every transition for curated edge cases, then thousands of
  seeded random legal states and full games. Assert money reconciliation, legal actions, a store
  required to trade, and no silent capacity overflow.

## Throughput and device selection

Measure environment steps per second and complete 20-team games per second at batch sizes 1, 8, 32,
64, and the largest batch fitting the available VRAM. Separate policy-forward time, simulator time,
host/device transfer time, and PPO update time. Choose CUDA only where end-to-end rollout throughput
beats CPU; CUDA availability alone is not evidence of speedup. Run a small CUDA smoke on the local
GTX 1050 Ti before increasing batch size. A future MPS backend for Apple Silicon is separate and
must pass the same parity suite.

## Rollout and real-server validation

First train/evaluate in simulation: 20-team lobbies, at least ten varied opponents, multiple seeds,
separate selection and held-out seeds, and metrics for final net worth, qualification/store rate,
rank, spread, and strategy diversity. Only candidates that pass parity and held-out checks proceed
to a small real-server validation set. Real-server timing/network behavior remains outside the
tensor simulator and is never inferred from simulated success.

## Risks

- Tie/order behavior or integer overflow can change auction winners and money; use reference
  transition comparisons and int64 bounds checks.
- Python strategic opponents can serialize otherwise batched training; port their public-state
  decisions to tensor rules or batch their policy inputs rather than calling them one by one.
- Too many fixed contract slots waste VRAM; choose capacity from configured game limits and fail
  explicitly on overflow.
- GPU work can be slower at low batch sizes; preserve a CPU selector based on measured end-to-end
  throughput.
- Observation or reward drift can invalidate old checkpoints; version the tensor environment and
  refuse incompatible checkpoints.
