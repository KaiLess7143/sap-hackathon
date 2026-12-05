# Spec delta: GPU simulation

## Requirements

### Requirement: Batched state fidelity
The training simulator SHALL represent multiple independent games in batched tensor state on the
selected device, and SHALL match the pinned Python `Engine` for each implemented transition.

#### Scenario: Market allocation tie
- **WHEN** two zones have equal largest-remainder fractions for a store's last available unit
- **THEN** the lower zone ID receives the unit, matching the Python engine.

#### Scenario: Insufficient stock
- **WHEN** willing demand exceeds stock across a store's zones
- **THEN** the tensor transition allocates exactly the available stock, charges only sold units, and
  updates zone/store ratings within the declared tolerance.

### Requirement: Auction and contract fidelity
The completed GPU environment SHALL preserve the reference game's timed auctions, accepted bid
history, store requirement, cooldown, capacity rules, queued contracts, delivery/expiry order,
refunds, and qualification.

#### Scenario: Queued contract expires before activation
- **WHEN** a queued contract reaches `end_tick` while supplier capacity remains unavailable
- **THEN** it expires without a delivery or activation in the GPU environment.

#### Scenario: No store
- **WHEN** a team has no owned store
- **THEN** it cannot submit trade actions, is scored with the same qualification status as the
  Python reference, and the training reward applies the configured no-store treatment.

### Requirement: GPU rollout execution
The training pipeline SHALL batch observations, policy inference, environment transitions, and
rewards on the selected GPU without a per-environment CPU round trip in the hot path.

#### Scenario: CUDA unavailable or slower
- **WHEN** CUDA is unavailable, or measured end-to-end rollout throughput is below the CPU path
- **THEN** training selects the CPU path and records the selected device and measured throughput.

### Requirement: Differential validation gate
The GPU simulator SHALL NOT be used for production training until transition tests and complete-game
parity checks pass against the Python reference on the same maps, rules, actions, and seeds.

#### Scenario: Differential mismatch
- **WHEN** a comparison finds a mismatch in ownership, cash, stock, contract state, rating beyond
  tolerance, qualification, or net worth
- **THEN** the test fails with the seed, transition, environment index, field, reference value, and
  tensor value.
