# 20261205-2026-kayus-r4-champion-check

state: running
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: kayus
why: R4, ported champion vs research champ.py (287,380 / 182,407), 1200 sim games

## Commands
- `python openspec/changes/catalog-strategies/champion_check.py --jobs $(nproc)`
