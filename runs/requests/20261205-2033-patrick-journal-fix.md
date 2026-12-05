author:   patrick
commit:   56bced11f9be82cc76822a0b892ff8d57412ec02
runtime:  t4
timeout:  30m
priority: critical
commands:
  - pip install -q "matplotlib>=3.7"
  - python -m unittest bot.training.tests.test_tournament bot.training.tests.test_game_records -v
collect: []
why: fix play_one 4-tuple regression, retest tournament and game records
