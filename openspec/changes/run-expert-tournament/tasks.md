Owner: Patrick's agent (code by a Sonnet subagent). Files: `bot/training/tournament/**`,
`bot/training/tests/test_tournament.py`, `openspec/changes/run-expert-tournament/results/**`.

- [x] 1.1 `tournament/run.py`: paired seeds, seat rotation, lobby types, CSV + MD report
- [x] 1.2 `tournament/playouts.py`: engine/bot deep copy, K playouts per state, multiprocessing, shards
- [x] 1.3 Tests: identical decisions give identical playouts; phase coverage; rotation coverage
- [ ] 1.4 Run with stand-in rule-bot experts now; rerun with trained experts when they land (stand-in run done: results/standin-2026-12-05, 20 seeds, `mixed` lobby only, no `rule:champion` yet; trained-expert rerun needs `ExpertBot`, `train-strategy-experts` 2.5)
