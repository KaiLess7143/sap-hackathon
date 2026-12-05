# 20261205-2203-patrick-r5-bc-two_store-v3

state: passed
runner: colab
commit: 0616ac8c0601927527bcee9e538cb6493e96a2e7
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 178
cu_spent: 0.11
author: patrick
why: BC two_store v2: early stopping, weight decay, 20-game play check (BC vs teacher ratio, target >= 0.85)

## Commands
- `python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 -v`
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_experts | 3 | 0 | 0 |
| bot.training.tests.test_experts_r5 | 10 | 0 | 0 |
| **total** | 13 | 0 | 0 |

Game records: 20

Collected files: `collected/`
