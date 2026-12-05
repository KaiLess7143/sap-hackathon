## Why

Step 4: merge the experts into one agent that picks or mixes strategies depending on the lobby. An
attention block reads the entity tokens (stores, suppliers, zones, rivals with their recent events
and cross-game memory) and builds the "mental picture" of the game; a router turns it into weights
over the experts. Research basis: sparse upcycling (Komatsuzaki et al., ICLR 2023), Soft MoE in deep
RL (Obando-Ceron et al., ICML 2024), in-context opponent modeling (TAO, ICLR 2024; OMIS, NeurIPS 2024).

## What Changes

- `MoEPolicy`: context encoder (transformer over the 87 tokens) + router + K expert MLPs loaded from
  `train-strategy-experts` checkpoints + auxiliary heads.
- Policy = mixture of the experts' per-head distributions weighted by the router.
- Freeze switch for experts; load-balancing loss; save/load as v6 `kind="moe"`.

## Capabilities

### New Capabilities
- `moe-policy`: the network, its outputs and losses.

## Impact

New: `bot/training/moe/model.py`, `bot/training/moe/losses.py`, `bot/training/tests/test_moe.py`.
