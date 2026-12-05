author:   patrick
commit:   main
runtime:  t4
stage:    r5
timeout:  20m
priority: critical
commands:
  - mkdir -p /tmp/sp && python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -60
  - python -m bot.training.sim_bench --games 20 --out /tmp/sp/cpy.json
  - bash runs/runner/pypy_bench.sh
collect:
  - /tmp/sp/
why: profile top 25 + CPython vs PyPy 3.10 timing and bit-identical check for the torch-free sim path
