# 20261205-2125-patrick-live-v6

state: passed
commit: b50aed6f46d47b275a7b72e2c64428b5c6fc83ec
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 9
cu_spent: 0.0
author: patrick
why: deploy-live-moe 1.1-1.3 live_v6 adapter, first run

## Commands
- `python -m unittest bot.training.tests.test_live_v6 bot.training.tests.test_live -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_live | 3 | 0 | 0 |
| bot.training.tests.test_live_v6 | 10 | 0 | 0 |
| **total** | 13 | 0 | 0 |
