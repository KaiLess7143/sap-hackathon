# 20261205-2028-patrick-r1-unit-tests

state: failed
commit: 5c6dc264c86a421b744d3719ebf7ab8c6579659e
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 216
cu_spent: 0.05
author: patrick
why: R1 baseline, every unit test on main

## Commands
- `python -m unittest -v bot.training.tests.test_datagen bot.training.tests.test_env_v6 bot.training.tests.test_game_records bot.training.tests.test_interface bot.training.tests.test_live bot.training.tests.test_live_v6 bot.training.tests.test_moe bot.training.tests.test_simulator bot.training.tests.test_strategies bot.training.tests.test_tournament bot.training.tests.test_training bot.training.tests.test_v6_expert_bot`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_datagen | 2 | 0 | 0 |
| bot.training.tests.test_env_v6 | 2 | 0 | 0 |
| bot.training.tests.test_game_records | 1 | 0 | 0 |
| bot.training.tests.test_interface | 13 | 0 | 0 |
| bot.training.tests.test_live | 3 | 0 | 0 |
| bot.training.tests.test_live_v6 | 10 | 0 | 0 |
| bot.training.tests.test_moe | 7 | 0 | 0 |
| bot.training.tests.test_simulator | 17 | 0 | 0 |
| bot.training.tests.test_strategies | 2 | 0 | 0 |
| bot.training.tests.test_tournament | 6 | 1 | 0 |
| bot.training.tests.test_v6_expert_bot | 1 | 2 | 0 |
| unittest.loader | 0 | 1 | 0 |
| **total** | 64 | 4 | 0 |
