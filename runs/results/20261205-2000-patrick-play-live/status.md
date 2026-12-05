# 20261205-2000-patrick-play-live

state: running
runner: colab
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: play_live launcher + FakeServer full-game log test (rule:champion live game)

## Commands
- `python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests.test_live_v6 -v`
