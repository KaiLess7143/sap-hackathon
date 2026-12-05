author:   patrick
commit:   4293a4d
runtime:  t4
stage:    r5
timeout:  40m
priority: critical
commands:
  - python -m bot.training.experts.r5 bc --experts two_store --workers 2 --no-playcheck
  - python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games 20 --workers 2 --out r5_work/diagnose/two_store
collect:
  - r5_work/diagnose
why: per-head teacher forcing table on the new bid grid; teacher (wrapped) vs raw teacher, BC vs both
