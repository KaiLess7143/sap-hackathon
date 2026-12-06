author:   jerry
commit:   main
runtime:  t4
runner:   colab
timeout:  30m
priority: normal
commands:
  - python -m bot.training.simulator.winner_real_game_eval --games 20 --workers 2 --first-seed 980000 --fields clones,game17,other_maps,top_heavy,calibrated,bots --json runs/results/winner-real-fields/train.json
  - python -m bot.training.simulator.winner_real_game_eval --games 20 --workers 2 --first-seed 980000 --fields game13,rich,poor --json runs/results/winner-real-fields/heldout.json
collect:
  - runs/results/winner-real-fields/
why: Compare Winner's late-auction caps with paired seeds on 12/17-derived and held-out 13/rich/poor game fields; report purchase quality, qualification, revenue, and shelf availability.
