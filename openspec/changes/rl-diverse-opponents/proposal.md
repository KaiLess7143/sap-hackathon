# Diverse opponents and public rival memory for RL

## Why

A policy trained mostly against one weak heuristic can exploit that pool and
fail against unfamiliar competitors. Previous evaluation also favored the
learner when equal-price contracts competed for supplier capacity.

## What

- Randomize PLAYING action order to remove fixed learner priority.
- Offer a reproducible pool of distinct legal opponent strategies and a
  held-out tournament on fixed seeds.
- Add short public rival summaries to observations, version checkpoints, and
  retrain policies on the new input.
- Compare the finalists with the strongest deterministic baseline before
  any live-bot port.

## Capabilities

- `rl-diverse-opponents`: fair, varied simulator opponents and public rival
  context for training and held-out comparisons.
