# 20261205-2150-patrick-r2-bench-t4

state: passed
commit: 9685fff42454d45c450e50a4405d2594269ac010
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 42
cu_spent: 0.0
author: patrick
why: R2 benchmark on t4 (sim workers vs vCPUs, BC/MoE/PPO step speed), feeds openspec/COMPUTE.md

## Commands
- `python -m bot.training.bench_compute --out runs/results/r2-bench-t4.json`

Collected files: `collected/`
