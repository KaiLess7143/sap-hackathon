# 20261205-2026-kayus-r3-independence

state: running
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: kayus
why: R3, the kept-strategy count is the number of experts (script never run yet)

## Commands
- `python -m bot.training.strategy_independence --seeds 0:20 --workers $(nproc)`
