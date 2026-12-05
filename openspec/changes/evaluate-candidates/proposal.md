## Why

Every later step needs one trustworthy way to compare agents: training picks checkpoints with it and
the final entry is chosen with it. Owner: Jerry, who already built the money reconciliation export.

## What Changes

- `evaluate.py`: candidates (rule bots, v5 PPO, v6 experts, MoE) in 20-team lobbies on fixed seed
  sets with seat rotation; selection seeds and held-out seeds kept apart.
- A held-out style list (styles never used in training) and lobby presets (rule-heavy, expert-heavy,
  mixed, champion-heavy).
- Report: mean, SD, paired 95% interval vs a reference, qualification, rank, stores, money breakdown.

## Capabilities

### New Capabilities
- `candidate-evaluation`: the shared evaluation harness and its reports.

## Impact

New: `bot/training/evaluate.py`, `bot/training/configs/eval/**`, tests. Reuses `benchmark_export.py`.
