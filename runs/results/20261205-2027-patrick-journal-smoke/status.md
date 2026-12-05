# 20261205-2027-patrick-journal-smoke

state: failed
commit: 920f25340cc88c12d1bbc5472538bcec0892ded5
runtime: t4
gpu: ? (? MB)
vcpus: ?
ram_mb: ?
wall_time_s: 0
cu_spent: ?
author: patrick
why: R0 smoke, game-record exporter and journal renderer, 20 short games

## Commands
- `pip install -q "matplotlib>=3.7"`
- `python -m unittest bot.training.tests.test_game_records -v`
- `python -m bot.training.tournament.run --participants rule:champion,rule:strong,rule:adaptive,rule:multi_supplier --lobby mixed --seeds 0:20 --ticks 40 --workers 2 --out runs/tmp-journal-smoke --records games/20261205-2027-patrick-journal-smoke`
- `python -m runs.journal.render --games games/20261205-2027-patrick-journal-smoke --out runs/journal/batch-001 --batch 1 --prev games/20261205-2027-patrick-journal-smoke`
- `du -sh games/20261205-2027-patrick-journal-smoke`
- `ls -l games/20261205-2027-patrick-journal-smoke | head -5`

Runner error: TypeError: TarFile.extractall() got an unexpected keyword argument 'filter'
