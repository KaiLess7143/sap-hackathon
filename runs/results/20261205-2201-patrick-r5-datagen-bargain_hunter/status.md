# 20261205-2201-patrick-r5-datagen-bargain_hunter

state: running
runner: colab
commit: 7a38ef8
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: R5 datagen for bargain_hunter (held-out styles and seeds 5000:5050, 10000:10050 excluded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts bargain_hunter --games 200 --workers 2`
