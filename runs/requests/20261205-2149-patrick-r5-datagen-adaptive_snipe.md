author:   patrick
commit:   484ce61
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 datagen --experts adaptive_snipe --games 200 --workers 2
collect: []
why: R5 datagen for adaptive_snipe (teacher untuned rule bot; held-out styles and seeds 5000:5050, 10000:10050 excluded; 20 games recorded)
