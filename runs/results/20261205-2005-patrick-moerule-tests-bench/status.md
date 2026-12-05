# 20261205-2005-patrick-moerule-tests-bench

state: failed
runner: colab
commit: 7fda8abe4b70deb439d484cf604d0015453cb1bf
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 58
cu_spent: 0.11
author: patrick
why: rule-bot MoE (moe_rule): unit tests incl. numpy-vs-torch router equivalence, and games/s for 500-tick 20-team games

## Commands
- `python -m unittest bot.training.tests.test_moe_rule bot.training.tests.test_play_live bot.training.tests.test_live_v6 bot.training.tests.test_tournament -v`
- `python -m bot.training.moe_rule.train bench --games 3`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_live_v6 | 10 | 0 | 0 |
| bot.training.tests.test_moe_rule | 6 | 0 | 0 |
| bot.training.tests.test_tournament | 7 | 0 | 0 |
| **total** | 23 | 0 | 0 |
