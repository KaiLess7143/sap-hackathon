author:   patrick
commit:   main
runtime:  t4
timeout:  20m
priority: critical
commands:
  - python -m bot.training.bench_compute --out runs/results/r2b-bench-t4.json
collect:
  - runs/results/r2b-bench-t4.json
why: R2b rerun of the t4 benchmark with longer sim levels (first run was 0.6 s per level, too short)
