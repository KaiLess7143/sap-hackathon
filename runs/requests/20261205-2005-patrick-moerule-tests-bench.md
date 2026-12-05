author:   patrick
commit:   main
runtime:  t4
timeout:  20m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_moe_rule bot.training.tests.test_play_live bot.training.tests.test_live_v6 bot.training.tests.test_tournament -v
  - python -m bot.training.moe_rule.train bench --games 3
collect: []
why: rule-bot MoE (moe_rule): unit tests incl. numpy-vs-torch router equivalence, and games/s for 500-tick 20-team games
