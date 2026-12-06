# Proposal

## Why

The resident CUDA gameplay prototype has only been measured on the bundled map and a synthetic StrongBot field. The current real-field calibration supplies a live-practice map and auction-price distribution, so CUDA parity and throughput should also be measured from those post-auction states.

## What Changes

- Add a reproducible benchmark that prepares games with the calibrated real-field auction, then runs the same PLAYING actions and economic ticks through CPU and resident CUDA.
- Report auction, CPU action, CUDA action, CPU transition, CUDA transition, parity, and end-to-end timings separately.
- Clearly label the remaining limitation: PLAYING actions are StrongBot profiles, not inferred real opponents.

## Out of Scope

- Changing the calibrated auction model, bot strategy, or real-field data.
- Claiming GPU speedup before a Colab GPU run measures it.

## Impact

Adds a CUDA real-field benchmark and documentation. No production bot behavior changes.
