Owner: Patrick's agent (code by a Sonnet subagent). Files: `bot/training/tournament/**`,
`bot/training/tests/test_tournament.py`, `openspec/changes/run-expert-tournament/results/**`.

- [ ] 1.1 `tournament/run.py`: paired seeds, seat rotation, lobby types, CSV + MD report
- [ ] 1.2 `tournament/playouts.py`: engine/bot deep copy, K playouts per state, multiprocessing, shards
- [ ] 1.3 Tests: identical decisions give identical playouts; phase coverage; rotation coverage
- [ ] 1.4 Run with stand-in rule-bot experts now; rerun with trained experts when they land
