# 20261205-2150-patrick-r2-bench-l4

state: failed
commit: main
runtime: l4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: R2 benchmark on l4 (sim workers vs vCPUs, BC/MoE/PPO step speed), feeds openspec/COMPUTE.md

## Commands
- `python -m bot.training.bench_compute --out runs/results/r2-bench-l4.json`

Runner error: KeyError: 'hw'
