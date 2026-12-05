# 20261205-2150-patrick-moe-league-smoke

state: failed
commit: 0455ffed5ba27577e60b35575e01ae0f6edc9d19
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 179
cu_spent: 0.11
author: patrick
why: re-run experts 2.4/2.5, live_v6 and the MoE league code together on the latest commit; smoke league run with 2 workers

## Commands
- `python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_experts bot.training.tests.test_live_v6 bot.training.tests.test_moe bot.training.tests.test_env_v6 bot.training.tests.test_moe_train bot.training.tests.test_training -v`
- `python -m bot.training.moe.train --smoke /content/moe_smoke --workers 2`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_env_v6 | 2 | 0 | 0 |
| bot.training.tests.test_live_v6 | 10 | 0 | 0 |
| bot.training.tests.test_moe | 7 | 0 | 0 |
| bot.training.tests.test_moe_train | 6 | 1 | 0 |
| bot.training.tests.test_tournament | 7 | 0 | 0 |
| bot.training.tests.test_training | 20 | 0 | 0 |
| bot.training.tests.test_v6_expert_bot | 2 | 1 | 0 |
| unittest.loader | 0 | 1 | 0 |
| **total** | 54 | 3 | 0 |
