author:   patrick
commit:   66d5fdf
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 datagen --experts rival_reader --games 120 --workers 2
collect: []
why: R5 datagen for rival_reader (held-out styles and seeds 5000:5050, 10000:10050 excluded)
