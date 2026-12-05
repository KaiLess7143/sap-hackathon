Owner: Patrick's agent (Claude). Files this change may touch: `bot/training/interface.py` (new),
`bot/training/simulator/public_memory.py`, `bot/training/env.py`, `bot/training/checkpoint.py`,
`bot/training/live.py`, `bot/training/tests/test_interface.py` (new). Other agents: do not edit these
files while this change is open; write to `notes/<you>.md` in this folder instead.

## 1. Observation

- [ ] 1.1 `interface.py`: caps, versions, `Observation(flat, tokens, token_mask)`, `encode(engine, team_id, rival_memory)`
- [ ] 1.2 Entity token features per `design.md` table; flat vector built from the same values
- [ ] 1.3 `PublicMemory`: per-rival ring buffer of the last 8 events (D7), still fed by simulator and live
- [ ] 1.4 Test: rival price/contract change does not change the observation (visibility flags off)

## 2. Actions

- [ ] 2.1 Heads, choices and masks per spec; `masks(engine, team_id)` for auction and playing
- [ ] 2.2 `apply_auction(engine, team_id, action)` and `apply_playing(engine, team_id, store_id, action)` enforcing server rules only
- [ ] 2.3 Tests: minimum raise 700 → 701; markup +3 on 20 → 23; masks with 2 stores owned or cash below minimum

## 3. Recorder

- [ ] 3.1 `record(engine, team_id, bot)`: intercept engine calls during the bot's decision, map to nearest action (D6), return (obs, action, mask, conversion_error)
- [ ] 3.2 Test: replaying recorded actions for StrongBot, MultiSupplier and AdaptiveBot reproduces their net worth within 5% over 5 seeds

## 4. Rival memory and versions

- [ ] 4.1 Cross-game JSON save/load keyed by `teamName` (D8); synthetic history sampler for training
- [ ] 4.2 `checkpoint.py`: store and check `observation_version` 6 / `action_version` 1; v5 path untouched
- [ ] 4.3 `env.py`: `interface_version` switch, v6 default only for new configs

## 5. Live parity

- [ ] 5.1 `live.py` builds the v6 observation from `LiveEngine`; save/load rival memory on FINISHED/LOBBY
- [ ] 5.2 Test: simulator state and its live mirror (FakeClient) give identical flat vectors and tokens

## 6. Done

- [ ] 6.1 All tests in `bot/training/tests` pass (torch tests on Colab)
- [ ] 6.2 Note in `notes/claude.md`: final flat dimension, token counts, recorder error per rule bot
