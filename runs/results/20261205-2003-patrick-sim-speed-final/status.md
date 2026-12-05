# 20261205-2003-patrick-sim-speed-final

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
why: numpy+cached _best_price; DIGEST must stay 62c20377481ebd11 and equivalence tests pass

## Commands
- `python -m unittest bot.training.tests.test_sim_equivalence bot.training.tests.test_simulator bot.training.tests.test_interface -v 2>&1 | tail -25`
- `python -m bot.training.sim_bench --games 20`
- `python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22`
