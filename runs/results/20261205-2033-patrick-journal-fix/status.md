# 20261205-2033-patrick-journal-fix

state: running
commit: 56bced11f9be82cc76822a0b892ff8d57412ec02
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: fix play_one 4-tuple regression, retest tournament and game records

## Commands
- `pip install -q "matplotlib>=3.7"`
- `python -m unittest bot.training.tests.test_tournament bot.training.tests.test_game_records -v`
