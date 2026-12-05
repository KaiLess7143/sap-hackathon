# 20261205-2202-patrick-r5-datagen-queue_jumper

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
why: R5 datagen for queue_jumper (held-out styles and seeds 5000:5050, 10000:10050 excluded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts queue_jumper --games 200 --workers 2`
