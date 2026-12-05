# 20261205-2204-patrick-r5-diagnose-two_store

state: passed
runner: colab
commit: ade3dd460b07f8cc523aede6926a92798bf99b88
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 1229
cu_spent: 0.44
author: patrick
why: BC gap diagnosis: per-head teacher forcing on the old BC, then datagen at 200 ticks + placeholder-label fix, BC retrain, play check, diagnose again

## Commands
- `python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 bot.training.tests.test_experts_diagnose -v`
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2 --no-playcheck`
- `python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games 20 --workers 2 --out r5_work/diagnose/two_store_old`
- `python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2 --ticks 200 --force`
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force`
- `python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games 20 --workers 2 --out r5_work/diagnose/two_store_new`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_experts | 3 | 0 | 0 |
| bot.training.tests.test_experts_diagnose | 10 | 0 | 0 |
| bot.training.tests.test_experts_r5 | 10 | 0 | 0 |
| **total** | 23 | 0 | 0 |

Game records: 40

Collected files: `collected/`
