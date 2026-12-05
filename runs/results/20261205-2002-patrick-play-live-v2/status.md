# 20261205-2002-patrick-play-live-v2

state: failed
runner: colab
commit: c48489c6ab2090c040ad5cb78f5de4f55f7c5f81
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 9
cu_spent: 0.0
author: patrick
why: rerun play_live fake-server test after fixing the fake's SSE chunking (parser was fine)

## Commands
- `python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests.test_live_v6 -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_live | 3 | 0 | 0 |
| bot.training.tests.test_live_v6 | 10 | 0 | 0 |
| **total** | 13 | 0 | 0 |
