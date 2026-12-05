# 20261205-2000-patrick-play-live

state: failed
runner: colab
commit: 7116ac8a595a2e044916a997e87943303ae48e8c
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 29
cu_spent: 0.0
author: patrick
why: play_live launcher + FakeServer full-game log test (rule:champion live game)

## Commands
- `python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests.test_live_v6 -v`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_live | 3 | 0 | 0 |
| bot.training.tests.test_live_v6 | 10 | 0 | 0 |
| **total** | 13 | 0 | 0 |
