# 20261205-2029-kayus-tune-round1

state: running
runner: colab
commit: main
runtime: t4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: kayus
why: first tuning pass of four catalog bots; run after the critical path (not blocking it); code never run yet

## Commands
- `python -m unittest bot.training.tests.test_param_mlp -v`
- `OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper --minutes 45 --workers $(nproc)`
