author:   kayus
commit:   main
runtime:  auto
timeout:  45m
priority: critical
commands:
  - python openspec/changes/catalog-strategies/champion_check.py --jobs $(nproc)
collect:
  - openspec/changes/catalog-strategies/results/champion-check/
why: R4, ported champion vs research champ.py (287,380 / 182,407), 1200 sim games
