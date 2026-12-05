## Why

Step 1 of the MoE pipeline (team decision 2026-12-05). Each strategy found here becomes one MLP
expert, trained by imitating its rule bot. The number of experts is the number of strategies that
pass the independence test, so the catalog decides the MoE's size and diversity. It is on the
critical path: expert training cannot start until it lands. **Target: first batch of rule bots on
`main` by 21:00 EET, the rest by 22:00.**

## What Changes

- Research: every distinct way to play SpiceRush, from the game manual, the 2026-12-05 match logs,
  our benchmarks, and published work on auctions and retail/supply games (TAC SCM, TacTex, RetailBench,
  ascending-auction bidding).
- One written spec per strategy (`strategies/<name>.md`, template in `design.md`).
- One rule bot per strategy in `simulator/rival_styles.py`, registered in `STYLES`.
- A script that measures independence between strategies and reports which ones merge.
- The 12 existing `STYLES` are the starting point: keep, merge, fix or drop each one.

## Capabilities

### New Capabilities
- `strategy-catalog`: the set of documented, tested, mutually independent rule-bot strategies that
  the expert-training step imitates.

### Modified Capabilities
<!-- none -->

## Impact

- `bot/training/simulator/rival_styles.py` (new classes, `STYLES` entries)
- New: `bot/training/strategy_independence.py`, `openspec/changes/catalog-strategies/strategies/*.md`
- Consumed by `train-strategy-experts` (Patrick's agent) and `run-expert-tournament`.
