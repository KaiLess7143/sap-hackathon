# Plan: one best model per game length (2026-12-05, decided by Kayus)

The playing tick count can change during the competition, so we keep one tuned model per length
(50, 100, 250, 500) and use the one closest to the round's length.

## Who runs what

Changed 2026-12-05 evening: Kayus's Mac does **all** lengths; Jerry has nothing to run.

| length | state |
|---|---|
| 500 | the seven bots are training |
| 50, 100, 250, then the 500 winner | queued, starts by itself when the 500 training ends |

```bash
OMP_NUM_THREADS=1 PYTHONPATH=. python -u openspec/changes/catalog-strategies/tune500/tune_ticks.py --ticks 50,100,250,500 --workers 10
```

If it stops, run the same command again: finished bots are skipped.

## What the script does for each length

1. Ranks the 20 bots (catalog plus three old styles, no held-out styles) in 200 games.
2. Tunes the numeric settings of the best seven (cross-entropy, 8 generations of 16 candidates,
   30 games each; 20 teams; half default map, half random maps).
3. A tuned version counts only if it beats the original on 400 unused games.
4. The seven play the same 400 unused games; the best score wins and goes to `best/ticks_NNN.json`.

Score = share of rivals beaten, -1 for a game without a store.

## Using the result

`best_model.make_bot(playing_ticks, team_id)` returns the bot for the closest trained length.
It is **not** wired into the live adapter yet (Patrick's part), and the bots in `rival_styles.py`
are unchanged, so the experts' teachers stay as they are.

## Limits

Rivals are our own bots, so the real server field may differ. The 500-tick results so far:
`queue_jumper` and `sniper` are clearly better tuned; `rival_reader` is not proven better.
