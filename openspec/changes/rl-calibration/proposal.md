# RL calibration against SpiceRush

## Why

The current trainer cannot start from this checkout: it expects a sibling SpiceRush repository for map YAMLs. Its simplified simulator also needs a measured comparison with the official server before a learned policy can be trusted in a match.

## What

- Record the official default map in the training package with its upstream source and allow an override for tournament maps.
- Run deterministic simulator checks and a short training/evaluation baseline.
- Correct any demonstrated simulator or training defects, then compare learned results with heuristic baselines under fixed seeds.
- Keep learned weights separate from the live Go bot until a real-server comparison shows an advantage.

## Capabilities

- `rl-calibration`: reproducible map loading, simulator rule checks, and fixed-seed policy comparisons before live deployment.

## Outcome

An executable, reproducible training path and evidence for or against deploying the learned strategy.
