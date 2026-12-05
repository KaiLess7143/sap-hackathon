# Proposal

## Why

The requested target lobby now has 20 player teams. The policy observation only has room for 15 rivals, so a 20-player game cannot be encoded or trained. With 24 stores available, the policy must also treat obtaining a store as the first condition for a useful result.

## What Changes

- **BREAKING:** Extend the fixed observation to 19 rival slots and increment its version; reject direct loads of older checkpoints.
- Provide an explicit, tested transfer from a 15-rival policy by preserving learned weights and zero-initializing the four new rival slots.
- Add 20-player training and evaluation configurations with 19 opponents, seat rotation, qualification counts, net worth, rank, and score deviation.
- Train and compare several strategies and checkpoints on held-out 20-player seeds, including direct rule baselines.
- Record dated results in `svai/` and validate finalists in a 20-player official-server practice game.

## Capabilities

### New Capabilities

- `crowded-lobby-training`: Encodes, trains, and evaluates policies in 20-player games with explicit checkpoint compatibility and mandatory-store qualification.

### Modified Capabilities

None; the project has no archived main specs yet.

## Impact

`bot/training/env.py`, `checkpoint.py`, `policy.py`, `pretrain.py`, `train.py`, `compare.py`, configs, tests, and `svai/` reports. V4 checkpoints remain readable by the explicit transfer utility, while ordinary V5 loading rejects them.
