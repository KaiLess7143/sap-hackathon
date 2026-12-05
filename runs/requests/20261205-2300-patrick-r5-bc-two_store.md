author:   patrick
commit:   7a38ef8
runtime:  t4
stage:    r5
timeout:  30m
priority: critical
commands:
  - python -m bot.training.experts.r5 bc --experts two_store --workers 2
collect: []
why: R5 bc for two_store (held-out styles and seeds 5000:5050, 10000:10050 excluded)
