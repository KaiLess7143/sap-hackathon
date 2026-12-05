author:   patrick
commit:   66d5fdf
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 datagen --experts monopoly_hunter --games 120 --workers 2
collect: []
why: R5 datagen for monopoly_hunter (held-out styles and seeds 5000:5050, 10000:10050 excluded)
