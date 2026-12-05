author:   patrick
commit:   0616ac8
runtime:  t4
stage:    r5
timeout:  45m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 -v
  - python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force
collect:
  - r5_work/bc/two_store/metrics.json
  - r5_work/bc/two_store/playcheck.json
why: BC two_store v2: early stopping, weight decay, 20-game play check (BC vs teacher ratio, target >= 0.85)
