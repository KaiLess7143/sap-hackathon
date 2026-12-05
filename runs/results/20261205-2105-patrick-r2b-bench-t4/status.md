# 20261205-2105-patrick-r2b-bench-t4

state: running
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: R2b rerun of the t4 benchmark with longer sim levels (first run was 0.6 s per level, too short)

## Commands
- `python -m bot.training.bench_compute --out runs/results/r2b-bench-t4.json`
