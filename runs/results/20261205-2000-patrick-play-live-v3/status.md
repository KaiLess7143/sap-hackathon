# 20261205-2000-patrick-play-live-v3

state: failed
runner: colab
commit: 379d70da83d37a35d0e221120393a1ea9951cf53
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 8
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
