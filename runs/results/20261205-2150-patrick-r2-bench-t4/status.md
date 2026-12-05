# 20261205-2150-patrick-r2-bench-t4

state: running
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: R2 benchmark on t4 (sim workers vs vCPUs, BC/MoE/PPO step speed), feeds openspec/COMPUTE.md

## Commands
- `python -m bot.training.bench_compute --out runs/results/r2-bench-t4.json`
