# 20261205-2001-patrick-sim-speed

state: passed
runner: colab
commit: 2b0c64800a4cd8d52afec9aa8b5c750f3103e080
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 122
cu_spent: 0.11
author: patrick
why: profile top 25 + CPython vs PyPy 3.10 timing and bit-identical check for the torch-free sim path

## Commands
- `mkdir -p /tmp/sp && python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -60`
- `python -m bot.training.sim_bench --games 20 --out /tmp/sp/cpy.json`
- `bash runs/runner/pypy_bench.sh`

collect: failed (ValueError: unsafe tar member '../../tmp/sp/pypy.json')

HF upload FAILED.
