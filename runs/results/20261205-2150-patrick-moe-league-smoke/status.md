# 20261205-2150-patrick-moe-league-smoke

state: running
commit: 0455ffe
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: re-run experts 2.4/2.5, live_v6 and the MoE league code together on the latest commit; smoke league run with 2 workers

## Commands
- `python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_experts bot.training.tests.test_live_v6 bot.training.tests.test_moe bot.training.tests.test_env_v6 bot.training.tests.test_moe_train bot.training.tests.test_training -v`
- `python -m bot.training.moe.train --smoke /content/moe_smoke --workers 2`
