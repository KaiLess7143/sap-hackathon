# 20261205-2001-patrick-sim-speed

state: running
runner: colab
commit: main
runtime: t4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: profile top 25 + CPython vs PyPy 3.10 timing and bit-identical check for the torch-free sim path

## Commands
- `mkdir -p /tmp/sp && python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -60`
- `python -m bot.training.sim_bench --games 20 --out /tmp/sp/cpy.json`
- `bash runs/runner/pypy_bench.sh`
