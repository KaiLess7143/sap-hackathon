# 20261205-2003-patrick-sim-speed-final

state: passed
runner: colab
commit: ea8736382e3868d268a0b5bb7a9361b6ed7257f9
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 26
cu_spent: 0.0
author: patrick
why: numpy+cached _best_price; DIGEST must stay 62c20377481ebd11 and equivalence tests pass

## Commands
- `python -m unittest bot.training.tests.test_sim_equivalence bot.training.tests.test_simulator bot.training.tests.test_interface -v 2>&1 | tail -25`
- `python -m bot.training.sim_bench --games 20`
- `python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22`

## Test report
| module | passed | failed | skipped |
|---|---|---|---|
| bot.training.tests.test_interface | 13 | 0 | 0 |
| bot.training.tests.test_simulator | 7 | 0 | 0 |
| **total** | 20 | 0 | 0 |
