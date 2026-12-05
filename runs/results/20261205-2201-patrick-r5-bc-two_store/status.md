# 20261205-2201-patrick-r5-bc-two_store

state: passed
runner: colab
commit: 7a38ef8726778f2cbc0af5610ec73b7dbb5fd46e
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 94
cu_spent: 0.09
author: patrick
why: R5 bc for two_store (held-out styles and seeds 5000:5050, 10000:10050 excluded)

## Commands
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2`
