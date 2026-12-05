# 20261205-2204-patrick-r5-datagen-bigzone_fighter

state: passed
runner: colab
commit: 7a38ef8726778f2cbc0af5610ec73b7dbb5fd46e
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 198
cu_spent: 0.0
author: patrick
why: R5 datagen for bigzone_fighter (held-out styles and seeds 5000:5050, 10000:10050 excluded)

## Commands
- `python -m bot.training.experts.r5 datagen --experts bigzone_fighter --games 200 --workers 2`

Game records: 20
