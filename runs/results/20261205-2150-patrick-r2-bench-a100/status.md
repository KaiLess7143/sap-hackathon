# 20261205-2150-patrick-r2-bench-a100

state: failed
commit: main
runtime: a100
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: R2 benchmark on a100 (sim workers vs vCPUs, BC/MoE/PPO step speed), feeds openspec/COMPUTE.md

## Commands
- `python -m bot.training.bench_compute --out runs/results/r2-bench-a100.json`

Runner error: RuntimeError: colab new failed: le. Install a recommended 3rd party backend package; or, install the keyrings.alt package if you want to use the non-recommended backends. See https://pypi.org/project/keyring for details.). You will be asked to sign in again on the next command. Unlock or configure your keyring, or use --auth=adc.

