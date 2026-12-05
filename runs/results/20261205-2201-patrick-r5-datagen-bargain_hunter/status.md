# 20261205-2201-patrick-r5-datagen-bargain_hunter

state: passed
runner: colab
commit: 7a38ef8726778f2cbc0af5610ec73b7dbb5fd46e
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 189
cu_spent: 0.0
author: patrick
why: R5 datagen for bargain_hunter (held-out styles and seeds 5000:5050, 10000:10050 excluded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts bargain_hunter --games 200 --workers 2`

Game records: 20
