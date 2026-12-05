# 20261205-2029-kayus-tune-round1

state: queued
runner: -
commit: dae7d91469417efbe98621085dda99fcf6b81ead
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 939
cu_spent: 0.33
author: kayus
why: first tuning pass of four catalog bots; run after the critical path (not blocking it); code never run yet

## Commands
- `python -m unittest bot.training.tests.test_param_mlp -v`
- `OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper --minutes 45 --workers $(nproc)`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_param_mlp | 6 | 0 | 0 |
| **total** | 6 | 0 | 0 |

Run interrupted by runner shutdown; will be retried.
