# 20261205-2110-patrick-experts-bot

state: failed
commit: b50aed6f46d47b275a7b72e2c64428b5c6fc83ec
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 64
cu_spent: 0.0
author: patrick
why: train-strategy-experts 2.4 normalisation and 2.5 V6ExpertBot, first run

## Commands
- `python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_experts -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_tournament | 6 | 1 | 0 |
| bot.training.tests.test_v6_expert_bot | 2 | 1 | 0 |
| unittest.loader | 0 | 1 | 0 |
| **total** | 8 | 3 | 0 |
