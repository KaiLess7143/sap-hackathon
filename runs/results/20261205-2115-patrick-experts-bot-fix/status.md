# 20261205-2115-patrick-experts-bot-fix

state: running
commit: 3dc9714
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: train-strategy-experts 2.4/2.5, fix of NormalisationTests (test bug: copy kept the stats)

## Commands
- `python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_training bot.training.tests.test_datagen -v`
