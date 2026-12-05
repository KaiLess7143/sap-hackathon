# Proposal

## Why

The learner currently trains on sealed bids and Python rounding rather than the competition server's timed auctions and Java arithmetic. Policies can exploit differences instead of learning profitable play.

## What Changes

- Pin the reference to lmarsanu/SpiceRush commit 1144c9b17402ff915b6285eb0aecfedd45bafaf0.
- Match economic arithmetic, contract limits, configurable rules, and sequential/zone-parallel incremental auctions with a virtual clock.
- Integrate repeated auction decisions and public auction state into training; expose own supply commitments without leaking rival contracts.
- **BREAKING**: version observations/checkpoints; reject incompatible checkpoints explicitly.
- Add reproducible rule regressions and comparison against reference Java code, documenting verified coverage and remaining transport differences.

## Capabilities

### New Capabilities

- `game-simulation`: Reproducible simulation of the competition's economic and auction rules for training.

### Modified Capabilities

None.

## Impact

Python training simulator, environment, policy/checkpoint integration, validation tools and documentation. No production-server changes or autonomous live deployment. Network transport, credentials and arbitrary packet latency are outside the in-process simulator; virtual arrival order and bid cooldown are explicit.
