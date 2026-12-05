# 20261205-2200-patrick-r5-datagen-two_store

state: running
runner: colab
commit: 73ed522
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: R5 datagen for two_store (teacher untuned rule bot; held-out styles and seeds 5000:5050, 10000:10050 excluded; 20 games recorded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2`
