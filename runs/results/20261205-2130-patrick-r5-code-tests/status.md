# 20261205-2130-patrick-r5-code-tests

state: running
commit: 261473e
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: train-strategy-experts 2.2 bc.py, 3.1 ppo_kl.py, r5 driver first run

## Commands
- `python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_ppo bot.training.tests.test_experts_r5 bot.training.tests.test_datagen -v`
