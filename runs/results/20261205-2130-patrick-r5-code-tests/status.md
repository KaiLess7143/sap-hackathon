# 20261205-2130-patrick-r5-code-tests

state: failed
commit: 261473e6c3083e9e2ff46b3ede26904a87906840
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 21
cu_spent: 0.0
author: patrick
why: train-strategy-experts 2.2 bc.py, 3.1 ppo_kl.py, r5 driver first run

## Commands
- `python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_ppo bot.training.tests.test_experts_r5 bot.training.tests.test_datagen -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_datagen | 2 | 0 | 0 |
| bot.training.tests.test_experts | 2 | 0 | 0 |
| bot.training.tests.test_experts_ppo | 4 | 2 | 0 |
| bot.training.tests.test_experts_r5 | 8 | 0 | 0 |
| **total** | 16 | 2 | 0 |
