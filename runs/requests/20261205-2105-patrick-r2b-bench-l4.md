author:   patrick
commit:   main
runtime:  l4
timeout:  20m
priority: critical
commands:
  - python -m bot.training.bench_compute --out runs/results/r2b-bench-l4.json
collect:
  - runs/results/r2b-bench-l4.json
why: R2b rerun of the l4 benchmark with longer sim levels (first run was 0.6 s per level, too short)
