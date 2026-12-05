## Why

Step 3: experts play each other, which ranks them and, more importantly, produces the router's
first training signal: for sampled game states, which expert would have done best from there.

## What Changes

- Tournament: every expert and kept rule bot in 20-team lobbies, paired seeds, seat rotation; payoff
  table by expert and lobby type.
- Router labels by counterfactual playouts: copy the engine at sampled states, play the rest of the
  game once per expert controlling the agent seat (everything else and the random seed identical),
  record final net worth per expert.

## Capabilities

### New Capabilities
- `expert-tournament`: payoff tables and router label datasets.

## Impact

New: `bot/training/tournament/` (`run.py`, `playouts.py`), tests. Outputs under
`openspec/changes/run-expert-tournament/results/` (CSV, MD) and label shards on HF `labels/`.
