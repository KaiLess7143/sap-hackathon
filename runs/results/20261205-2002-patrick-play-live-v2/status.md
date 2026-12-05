# 20261205-2002-patrick-play-live-v2

state: running
runner: colab
commit: main
runtime: t4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: rerun play_live fake-server test after fixing the fake's SSE chunking (parser was fine)

## Commands
- `python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests.test_live_v6 -v`
