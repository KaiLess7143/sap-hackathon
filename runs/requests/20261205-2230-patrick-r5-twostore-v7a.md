author:   patrick
commit:   4293a4d
runtime:  t4
stage:    r5
timeout:  45m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_interface bot.training.tests.test_env_v6 bot.training.tests.test_datagen bot.training.tests.test_v6_expert_bot bot.training.tests.test_experts bot.training.tests.test_experts_diagnose -v
  - python -m bot.training.experts.r5 datagen --experts two_store --games 120 --workers 2 --force
  - python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force
collect:
  - r5_work/bc/two_store/metrics.json
  - r5_work/bc/two_store/playcheck.json
why: new bid grid (action v2) + obs v7: tests, two_store mixed-horizon datagen, BC, 20-game play check
