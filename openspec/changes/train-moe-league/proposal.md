## Why

Step 5: train the MoE so it picks the right expert against real opponents and keeps improving
against copies of itself and other strong bots.

## What Changes

- Phase 1 (experts frozen): supervised router + encoder on playout labels and auxiliary heads, then
  PPO on router + encoder only.
- Phase 2 (all trainable): PPO + KL of each expert to its starting weights + load balancing +
  auxiliary losses.
- League: 40% MoE snapshots, 30% expert MLPs, 20% rule bots (champion and archetypes included),
  10% v5 PPO and others; held-out styles never used.
- Synthetic cross-game rival memory for simulated rivals (from `define-agent-interface` 4.1b).
- Three combinations: all experts, best 4 by tournament, most different 4.

## Capabilities

### New Capabilities
- `moe-training`: the two-phase league training and its outputs.

## Impact

New: `bot/training/moe/train.py`, `bot/training/moe/league.py`, configs under
`bot/training/configs/moe/`. Checkpoints to HF `moe/<combo>/`.
