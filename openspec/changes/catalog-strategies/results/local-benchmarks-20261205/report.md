# Local benchmarks, 2026-12-05 (Kayus)

Run on Kayus's Mac at his request, outside the `runs/requests` queue. Code: commit `76f6d5d`.
Machine: Apple M5, 10 cores, Python 3.15.2, numpy 2.5.5. Rule bots only, nothing was trained or tuned.

## Actual run time

| what | games | wall time |
|---|---|---|
| 20 teams, 50 ticks, 1 core | 20 | 1.25 s (0.062 s per game) |
| 20 teams, 50 ticks, 10 processes | 20 | 0.45 s |
| 20 teams, 500 ticks, mixed field, 10 processes | 100 | 11 s |
| 20 teams, 500 ticks, mixed + copies, 10 processes | 2600 | 346 s |
| unit tests, every module one after another | 18 modules | 98.7 s |

Tests: 16 modules pass. `test_game_records` fails to import here (no `matplotlib` on this Mac).
`test_play_live::test_full_game_logs` fails: no `parse_error` kind in the log (not investigated).
Slowest: `test_strategies` 30.1 s, `test_moe_train` 29.5 s, `test_tournament` 13.9 s.

## 500 ticks: what it shows

- Mixed field of 20 different bots: `sniper` first (1,243,325 mean), then `queue_jumper`, `rival_reader`,
  `bargain_hunter`, `champion` (981,624). `two_store`, the safe pick of R3 at 100 ticks, is 10th.
- Copies of one strategy: value per copy mostly falls as copies grow. `sniper` is best at 1-5 copies, but from
  10 copies it often ends without a store (76-82% with a store).
- `queue_jumper` gets a store in every game at every copy count and holds up best at 10-15 copies.
- With 20 copies `sniper` and `bargain_hunter` give identical numbers (not investigated).
- `sniper` often had no store in the 50-tick run and always has one at 500 ticks: the horizon changes the
  result a lot. Only our own bots as rivals; the real server field may differ.

Full tables: `crowd500.txt`, `bench20.txt`, `testtimes.txt`. Every seat: `crowd500.csv.gz`.
Scripts: run from the repo root with `PYTHONPATH=.`.
