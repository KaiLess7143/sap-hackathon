author:   patrick
commit:   main
runtime:  t4
stage:    r5
timeout:  15m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_sim_equivalence bot.training.tests.test_simulator bot.training.tests.test_interface -v 2>&1 | tail -25
  - python -m bot.training.sim_bench --games 20
  - python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22
why: numpy+cached _best_price; DIGEST must stay 62c20377481ebd11 and equivalence tests pass
