# 20261205-2203-patrick-r5-datagen-value

state: running
runner: colab
commit: 7a38ef8
runtime: t4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: R5 datagen for value (held-out styles and seeds 5000:5050, 10000:10050 excluded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts value --games 200 --workers 2`
