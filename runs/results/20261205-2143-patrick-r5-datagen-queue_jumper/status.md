# 20261205-2143-patrick-r5-datagen-queue_jumper

state: failed
runner: colab
commit: 484ce612217684458c8a29a21f1619d48130b044
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 13
cu_spent: 0.0
author: patrick
why: R5 datagen for queue_jumper (teacher untuned rule bot; held-out styles and seeds 5000:5050, 10000:10050 excluded; 20 games recorded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts queue_jumper --games 200 --workers 2`
