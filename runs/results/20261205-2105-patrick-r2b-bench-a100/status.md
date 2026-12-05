# 20261205-2105-patrick-r2b-bench-a100

state: passed
commit: 725cbd2942d52e28176322780a48b2072fd98dfe
runtime: a100
gpu: NVIDIA A100-SXM4-40GB (40960 MB)
vcpus: 12
ram_mb: 85477
wall_time_s: 211
cu_spent: 0.0
author: patrick
why: R2b rerun of the a100 benchmark with longer sim levels (first run was 0.6 s per level, too short)

## Commands
- `python -m bot.training.bench_compute --out runs/results/r2b-bench-a100.json`

Collected files: `collected/`
