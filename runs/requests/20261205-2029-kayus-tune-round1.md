author:   kayus
commit:   main
runtime:  auto
timeout:  90m
priority: normal
commands:
  - python -m unittest bot.training.tests.test_param_mlp -v
  - OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper --minutes 45 --workers $(nproc)
collect:
  - openspec/changes/tune-strategy-bots/results/
  - bot/training/tuned/
why: first tuning pass of four catalog bots; run after the critical path (not blocking it); code never run yet
