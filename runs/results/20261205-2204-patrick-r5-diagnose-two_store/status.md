# 20261205-2204-patrick-r5-diagnose-two_store

state: running
runner: colab
commit: ade3dd4
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: BC gap diagnosis: per-head teacher forcing on the old BC, then datagen at 200 ticks + placeholder-label fix, BC retrain, play check, diagnose again

## Commands
- `python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 bot.training.tests.test_experts_diagnose -v`
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2 --no-playcheck`
- `python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games 20 --workers 2 --out r5_work/diagnose/two_store_old`
- `python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2 --ticks 200 --force`
- `python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force`
- `python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games 20 --workers 2 --out r5_work/diagnose/two_store_new`
