author:   patrick
commit:   66d5fdf
runtime:  t4
stage:    r5
timeout:  45m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_interface bot.training.tests.test_env_v6 bot.training.tests.test_datagen bot.training.tests.test_v6_expert_bot -v
  - python -m bot.training.experts.r5 datagen --experts two_store --games 120 --workers 2 --force
  - python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force
collect:
  - r5_work/bc/two_store/metrics.json
  - r5_work/bc/two_store/playcheck.json
why: new obs (horizon features, v7): interface tests, two_store datagen on mixed horizons 200/500/1000, BC, 20-game play check
