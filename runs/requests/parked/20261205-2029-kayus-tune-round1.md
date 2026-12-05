author:   kayus
commit:   main
runtime:  t4
timeout:  90m
priority: normal
commands:
  - python -m unittest bot.training.tests.test_param_mlp -v
  - OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots two_store,queue_jumper,bargain_hunter --minutes 75 --workers $(nproc) --out openspec/changes/tune-strategy-bots/results/round1b --hf-prefix tune/round1b
collect:
  - openspec/changes/tune-strategy-bots/results/
  - bot/training/tuned/
why: tune the three most useful kept bots (R3); budget fits 2 vCPUs and the state survives a stopped session (HF tune/round1b)
