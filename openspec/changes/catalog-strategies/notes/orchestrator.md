# orchestrator: deterministic expert selector with memory

Code: `bot/training/orchestrator/` (features, memory, selector, bot, sim harness). Tests: `bot/training/tests/test_orchestrator.py` (6 pass on Colab).

## What it does
- Before the auction it computes pre-game features (log T, teams, stores per team, share of 2-zone stores, zone population mean and CV, cash), finds the k=5 nearest past games per pool expert, and plays the expert with the best distance-weighted rank score. Ties go to the fixed pool order. Live records weigh 3x. Far records are shrunk to a neutral 0.5.
- `--mode practice` adds a deterministic UCB bonus; `--mode final` uses exploitation only.
- Any selector exception falls back to `winner`. A corrupt or missing memory file falls back to the seeded prior (`seed_memory.json`).
- Memory: one record per finished game (features, plan, rank, net worth, team names). Written atomically (temp file + rename).
- Reuses `RuleMoEBot` (expert container, open-bidding switch). Not built: mid-game switching, phase split, rival-learner profiles in the selector (the cut-scope run had no time; the `counter` expert uses the learner internally).

## Sweep (seed memory): real map, 9 candidates x T 250/500 x teams 14/20 x calibrated/styles fields, 5 games per cell (40 per expert)
Score = (teams - rank)/(teams - 1), 0 if DNQ.

| expert | score | mean rank | DNQ | net 250 | net 500 |
|---|---|---|---|---|---|
| winner | 0.850 | 3.2 | 0 | 1,128,147 | 2,791,738 |
| counter | 0.829 | 3.5 | 0 | 1,142,925 | 2,572,768 |
| apex | 0.787 | 4.3 | 0 | 1,016,579 | 2,647,484 |
| rival_reader | 0.551 | 8.4 | 0 | 887,802 | 1,885,194 |
| two_store | 0.506 | 9.3 | 0 | 900,121 | 1,806,944 |
| champion | 0.496 | 9.3 | 0 | 888,840 | 1,746,526 |
| bargain_hunter | 0.495 | 9.3 | 0 | 894,590 | 1,631,278 |
| queue_jumper | 0.481 | 9.6 | 0 | 865,087 | 1,676,295 |
| monopoly_hunter | 0.196 | 13.8 | 0 | 584,796 | 1,017,903 |

Pool (priority order): winner, counter, apex, rival_reader, two_store. Fallback: winner.
Caveat: the field is our own simulated bots (calibrated auction field and a styles mix that includes winner/climber/playbot clones), so absolute ranks are not predictions for the live field.

## Paired eval (Colab, real map, 20 teams, seeds 50000+, memory = seed_memory.json, 40 games per arm per T: 20 calibrated + 20 styles)

| arm | rank 500 | net 500 | rank 250 | net 250 | DNQ |
|---|---|---|---|---|---|
| winner | 3.10 | 2,277,645 | 3.58 | 1,105,903 | 0 |
| counter | 3.08 | 2,294,808 | 3.42 | 1,132,970 | 0 |
| apex | 3.80 | 2,070,703 | 4.70 | 967,264 | 0 |
| rival_reader | 12.30 | 1,260,763 | 9.03 | 757,461 | 0 |
| two_store | 13.78 | 1,179,555 | 9.43 | 749,447 | 0 |
| orchestrator | 3.30 (picked counter) | 2,222,959 | 3.33 (picked winner) | 1,109,788 | 0 |

Result: the orchestrator does NOT beat the best single expert. It ties it within noise (40 games per arm; rank sd is about 2) because winner and counter dominate every config of the sweep, so the selector rightly picks one of them. The value is the memory: it will change its pick only when live records show another expert winning near the same features. In `final` mode with the seeded prior this means "winner or counter".
Recommendation: use `--bot orchestrator --mode final` only if you want the live record kept and the automatic fallback; otherwise `rule:winner` / `counter` is equivalent.

## Live command
```
SPICERUSH_API_KEY=... python -m bot.training.play_live --bot orchestrator --memory runs/orchestrator_memory.json --mode final \
  --server <URL> --team "<team>" --playing-ticks <N> --no-snipe --avoid-teams "<our other teams>"
```
Use `--mode practice` in practice games only (adds exploration). The record is appended after the game; commit `runs/orchestrator_memory.json` if you want it kept.

## Not done (scope cut)
Mid-game switching and phase split; rival-learner profiles as selector features; generated maps and clone fields in the sweep; tuned (tune500) experts; sweep had 5 games per cell, not 10.
