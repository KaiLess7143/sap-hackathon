# 20261205-2002-patrick-sim-speed-check

state: passed
runner: colab
commit: 0c4a73cb2c5e51222d466bba0caf25c6051e6850
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 31
cu_spent: 0.0
author: patrick
why: speedup of _best_price/price-table fixes vs baseline 7a7f78e; digest must match; golden values for test_sim_equivalence

## Commands
- `git worktree add /tmp/base 7a7f78e`
- `cp bot/training/sim_bench.py /tmp/base/bot/training/ && cd /tmp/base && python -m bot.training.sim_bench --games 20`
- `python -m bot.training.sim_bench --games 20`
- `python -c "import json,sys,subprocess;from bot.training.sim_bench import run;print('GOLD',json.dumps({s:v for s,v in run(range(100,104)).items()}))"`
- `python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22`
