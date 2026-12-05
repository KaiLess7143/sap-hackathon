author:   patrick
commit:   ffefa4b110e4497b54729b60e9729c21e8b1de02
runtime:  t4
timeout:  20m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_moe_train bot.training.tests.test_moe -v
  - python -m bot.training.moe.train --smoke /content/moe_smoke --workers 2
why: verify MoE league resume fix (done phase kept phase_update)
