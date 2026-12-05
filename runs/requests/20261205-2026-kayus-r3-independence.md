author:   kayus
commit:   main
runtime:  auto
timeout:  45m
priority: critical
commands:
  - python -m bot.training.strategy_independence --seeds 0:20 --workers $(nproc)
collect:
  - openspec/changes/catalog-strategies/results/independence/
why: R3, the kept-strategy count is the number of experts (script never run yet)
