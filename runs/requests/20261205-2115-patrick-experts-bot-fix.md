author:   patrick
commit:   3dc9714
runtime:  t4
timeout:  30m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_training bot.training.tests.test_datagen -v
collect: []
why: train-strategy-experts 2.4/2.5, fix of NormalisationTests (test bug: copy kept the stats)
