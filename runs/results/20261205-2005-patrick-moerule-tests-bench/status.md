# 20261205-2005-patrick-moerule-tests-bench

state: running
runner: colab
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: rule-bot MoE (moe_rule): unit tests incl. numpy-vs-torch router equivalence, and games/s for 500-tick 20-team games

## Commands
- `python -m unittest bot.training.tests.test_moe_rule bot.training.tests.test_play_live bot.training.tests.test_live_v6 bot.training.tests.test_tournament -v`
- `python -m bot.training.moe_rule.train bench --games 3`
