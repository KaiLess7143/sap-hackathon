author:   patrick
commit:   ade3dd4
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 datagen --experts bargain_hunter --games 200 --workers 2 --ticks 200 --force
collect: []
why: R5 datagen rerun at 200 ticks for bargain_hunter (first run used the 50-tick default)
