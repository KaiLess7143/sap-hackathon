# 20261205-2202-patrick-r5-bc-two_store-v2

state: running
runner: colab
commit: 49b8f31
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: BC two_store v2: early stopping, weight decay, 20-game play check (BC vs teacher ratio, target >= 0.85)

## Commands
- `python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 -v`
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force`
