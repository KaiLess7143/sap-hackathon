## Why

The MoE pipeline (team decision, 2026-12-05) trains one MLP expert per strategy, then merges the
experts under an attention router. Experts can only be merged if every one of them reads the same
observation and writes the same actions, so this interface must be fixed before any expert trains.
The current interface (`env.py`, observation v5) also cannot express the moves that decide games:
offering a whole unit above a supplier's list price, raising a bid by a small step over the visible
high bid, or setting a price to the unit. It also caps the map at 24 stores / 8 zones / 7 suppliers
and 20 teams.

## What Changes

- One shared observation with two views, built from public data and the team's own state only:
  - a fixed-size **flat vector** that every expert MLP reads;
  - **entity tokens** (global, self, stores, suppliers, zones, rivals with their last 8 public
    events) that the MoE router's attention block reads.
- A finer action space with masks for every head:
  - auction: store pointer, plus 12 bid choices (pass, minimum raise, raises relative to the
    visible high bid, fractions of cash);
  - playing: absolute price steps of 2 money units, supplier pointer, whole-unit markup +0..+5,
    8 quantity steps, 5 durations, contract none/sign/cancel.
- **Action recording**: a rule bot's engine calls are converted to the nearest interface action,
  so experts can be trained by imitating rule bots (`train-strategy-experts`).
- **Cross-game rival memory**: per `teamName` public statistics, saved after a game and loaded at
  the start of the next one.
- Larger caps: 32 stores, 12 zones, 10 suppliers, 31 rivals (32 teams).
- **BREAKING**: observation version 6 and action version 1. Checkpoints from v5 (PPO40,
  storefirst100, the official-auction run) stay usable as league rivals through their own encoder,
  but cannot be upcycled into experts.

## Capabilities

### New Capabilities
- `agent-interface`: the observation (flat vector and entity tokens), the action space with masks,
  the action recorder, cross-game rival memory and the version check, shared by the simulator and
  the live adapter.

### Modified Capabilities
<!-- none: openspec/specs/ is empty -->

## Impact

- New module `bot/training/interface.py`; `env.py` keeps v5 for old checkpoints.
- `simulator/public_memory.py` gains the per-rival event history.
- `checkpoint.py` records `observation_version` and `action_version`.
- `live.py` must build the same observation from `LiveEngine` (it is an `Engine` subclass).
- Blocks `train-strategy-experts`, `run-expert-tournament`, `add-moe-router`, `train-moe-league`,
  `deploy-live-moe`.
