# 20261205-2033-patrick-journal-fix

state: passed
commit: 56bced11f9be82cc76822a0b892ff8d57412ec02
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 68
cu_spent: 0.0
author: patrick
why: fix play_one 4-tuple regression, retest tournament and game records

## Commands
- `pip install -q "matplotlib>=3.7"`
- `python -m unittest bot.training.tests.test_tournament bot.training.tests.test_game_records -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_game_records | 1 | 0 | 0 |
| bot.training.tests.test_tournament | 7 | 0 | 0 |
| **total** | 8 | 0 | 0 |
