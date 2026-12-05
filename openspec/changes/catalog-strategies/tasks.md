Owner: Kayus (KaiLess7143) and his agent. Files this change may touch:
`bot/training/simulator/rival_styles.py`, `bot/training/strategy_independence.py` (new),
`bot/training/tests/test_strategies.py` (new), and everything under
`openspec/changes/catalog-strategies/`. Questions or results: write `notes/kayus.md` in this
folder. Patrick's agent reads it and answers in `notes/claude.md`.

## 1. Research (until 20:00 EET)

- [ ] 1.1 Read `docs/GAME_MANUAL.md` (upstream, pinned 1144c9b), `svai/` updates and benchmarks, and the match logs
- [x] 1.2 Collect candidate strategies along the 4 axes in `design.md` D1; aim for 8–12
- [x] 1.3 For each of the 12 existing `STYLES`: keep, merge, fix or drop, with one line why

## 2. Specs and rule bots (first batch by 21:00, rest by 22:00 EET)

- [x] 2.1 One `strategies/<name>.md` per candidate, using the D2 template
- [x] 2.2 One rule bot per candidate in `rival_styles.py`, registered in `STYLES`
- [x] 2.3 `test_strategies.py`: smoke test per bot (20 seeds, 20 teams, 10 s rounds, ≥ 18/20 qualify, no exceptions or rejected actions)
- [x] 2.4 Push each bot as soon as it passes; do not wait for the whole batch

## 3. Independence (by 22:30 EET)

- [x] 3.1 `strategy_independence.py` per `design.md` D4
- [ ] 3.2 Run it on all candidates; commit the report (`report.md` + CSVs in this folder)
- [ ] 3.3 Final list of kept strategies at the top of `report.md`: this is the expert count
