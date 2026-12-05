# 20261205-2112-patrick-moe-league-resume

state: passed
commit: ffefa4b110e4497b54729b60e9729c21e8b1de02
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 236
cu_spent: 0.11
author: patrick
why: verify MoE league resume fix (done phase kept phase_update)

## Commands
- `python -m unittest bot.training.tests.test_moe_train bot.training.tests.test_moe -v`
- `python -m bot.training.moe.train --smoke /content/moe_smoke --workers 2`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_moe | 7 | 0 | 0 |
| bot.training.tests.test_moe_train | 7 | 0 | 0 |
| **total** | 14 | 0 | 0 |
