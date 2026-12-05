author:   patrick
commit:   caf904639941dd475dfd9d5565c53a66f41d8bd0
runtime:  t4
timeout:  45m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_experts bot.training.tests.test_live_v6 bot.training.tests.test_moe bot.training.tests.test_env_v6 bot.training.tests.test_moe_train -v
  - python -m bot.training.moe.train --smoke /content/moe_smoke --workers 2
collect:
  - /content/moe_smoke/run/metrics.jsonl
why: re-run experts 2.4/2.5, live_v6 and the MoE league code together on the latest commit; smoke league run with 2 workers
