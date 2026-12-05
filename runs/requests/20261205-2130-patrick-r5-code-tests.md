author:   patrick
commit:   261473e
runtime:  t4
timeout:  30m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_ppo bot.training.tests.test_experts_r5 bot.training.tests.test_datagen -v
collect: []
why: train-strategy-experts 2.2 bc.py, 3.1 ppo_kl.py, r5 driver first run
