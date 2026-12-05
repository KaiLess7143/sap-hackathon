author:   patrick
commit:   main
runtime:  t4
timeout:  15m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests.test_live_v6 -v
collect: []
why: play_live launcher + FakeServer full-game log test (rule:champion live game)
