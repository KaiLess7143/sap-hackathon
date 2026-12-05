author:   patrick
commit:   66d5fdf
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 datagen --experts bigzone_fighter --games 120 --workers 2 --force
collect: []
why: R5 datagen rerun at 200 ticks for bigzone_fighter (first run used the 50-tick default)
