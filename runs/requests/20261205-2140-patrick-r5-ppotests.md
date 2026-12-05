author:   patrick
commit:   484ce61
runtime:  t4
timeout:  20m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_experts_ppo -v
collect: []
why: train-strategy-experts 3.1 ppo_kl tests, resume tests fixed
