author:   patrick
commit:   7a38ef8
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 datagen --experts bigzone_fighter --games 200 --workers 2
collect: []
why: R5 datagen for bigzone_fighter (held-out styles and seeds 5000:5050, 10000:10050 excluded)
