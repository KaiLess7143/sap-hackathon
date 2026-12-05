# 20261205-2140-patrick-r5-ppotests

state: passed
commit: 484ce612217684458c8a29a21f1619d48130b044
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 26
cu_spent: 0.0
author: patrick
why: train-strategy-experts 3.1 ppo_kl tests, resume tests fixed

## Commands
- `python -m unittest bot.training.tests.test_experts_ppo -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_experts_ppo | 6 | 0 | 0 |
| **total** | 6 | 0 | 0 |
