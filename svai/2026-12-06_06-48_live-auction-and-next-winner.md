# Durlea auction and next Winner variant — 2026-12-06 06:48 EET

## Current real-server auction

Source: runs/live/20261206T044249Z-apex/events.jsonl CLOSED auction events and initial /game/state map. This is auction progress, not the final game score. Value is sum(population / number of stores in zone), not guaranteed realized customers.

| Team | Store | Zones | Static value | Paid |
|---|---|---:|---:|---:|
| Rival Leader / Apex | Outpost 09 | 2 | 223.5 | 53,655 |
| Rival Leader / Apex | Outpost 26 | 2 | 239.5 | 19,989 |
| Echipa 13 / Winner | Outpost 15 | 2 | 269.5 | 92,500 |
| Echipa 14 / Climber | Outpost 30 | 1 | 106 | 26,611 |
| Echipa 14 / Climber | Outpost 05 | 1 | 107 | 12,918 |

Rival Leader: total 73,644 spent, 26,356 cash, 463 combined static value. Winner: 92,500 spent, 7,500 cash, 269.5 static value at this observation. Climber: 39,529 spent, 60,471 cash, but only 213 combined value. Cheap acquisitions or a large bank alone do not ensure good performance.

## Next game requested by user

Echipa 14 will run Winner with first_max=0.80 and keep=15,000. The change is queued in runs/live-params/climber.json and resolved only when the next play_live process starts. The current Climber game is not restarted. Echipa 13 keeps baseline Winner, Rival Leader keeps Apex. This variant is experimental and has no live result yet. Winner's qualification escape still permits the secure reserve rule in code.

## Monitoring and research

Local monitor PID metadata: runs/live-supervisor/20261206T043656Z/monitor.pid. Status refresh interval 30 seconds; svai/LIVE_STATUS.md and live_status.json. Separate post-game process emits recommendations, not automatically applied changes, because the 20-seed reserve-only probe did not show an improvement. Snapshots per game: parameters.json. No credentials in this document or parameter files.

Calibrated research: 20 games per variant with 20 teams / 500 ticks. Winner baseline top7=3/20, Winner keep10k=2/20, Apex=17/20. Existing Diana variant top7=18/20. These are simulator results on a limited calibrated field, not real-server results or evidence that Diana necessarily wins live. Raw results and limitations are in the dated probe JSON/Markdown.

Validation: 4 existing play_live tests passed; successful override recording and atomic invalid-value rejection verified for Winner/Apex; next-game assignment applied only for Echipa 14 and rejected for an unrelated team. Monitor successive polls preserved status and error counts. No live game result is claimed here.
