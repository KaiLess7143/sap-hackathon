# 20261205-2141-patrick-r5-datagen-two_store

state: running
runner: colab
commit: 484ce61
runtime: t4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: R5 datagen for two_store (teacher untuned rule bot; held-out styles and seeds 5000:5050, 10000:10050 excluded; 20 games recorded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2`
