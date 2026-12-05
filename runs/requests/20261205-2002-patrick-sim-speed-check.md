author:   patrick
commit:   main
runtime:  t4
stage:    r5
timeout:  15m
priority: critical
commands:
  - git worktree add /tmp/base 7a7f78e
  - cp bot/training/sim_bench.py /tmp/base/bot/training/ && cd /tmp/base && python -m bot.training.sim_bench --games 20
  - python -m bot.training.sim_bench --games 20
  - python -c "import json,sys,subprocess;from bot.training.sim_bench import run;print('GOLD',json.dumps({s:v for s,v in run(range(100,104)).items()}))"
  - python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22
why: speedup of _best_price/price-table fixes vs baseline 7a7f78e; digest must match; golden values for test_sim_equivalence
