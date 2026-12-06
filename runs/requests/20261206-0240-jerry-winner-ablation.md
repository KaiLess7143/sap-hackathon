author:   jerry
commit:   main
runtime:  t4
runner:   colab
timeout:  30m
priority: normal
commands:
  - python -m bot.training.simulator.winner_robust_eval --games 40 --workers 2 --first-seed 980000 --json runs/results/winner-ablation/winner_40.json
collect:
  - runs/results/winner-ablation/
why: Paired ablation of current Winner, second-store bids at 75% or 100% in the final three stores, and the 89k elite cap across all four clone fields.
