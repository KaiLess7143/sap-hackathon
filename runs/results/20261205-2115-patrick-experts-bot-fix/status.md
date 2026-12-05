# 20261205-2115-patrick-experts-bot-fix

state: passed
commit: 3dc9714ef210acc6a057d1dbd2a91b4706e0315a
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 71
cu_spent: 0.0
author: patrick
why: train-strategy-experts 2.4/2.5, fix of NormalisationTests (test bug: copy kept the stats)

## Commands
- `python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.training.tests.test_training bot.training.tests.test_datagen -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_datagen | 2 | 0 | 0 |
| bot.training.tests.test_tournament | 7 | 0 | 0 |
| bot.training.tests.test_training | 20 | 0 | 0 |
| bot.training.tests.test_v6_expert_bot | 3 | 0 | 0 |
| **total** | 32 | 0 | 0 |
