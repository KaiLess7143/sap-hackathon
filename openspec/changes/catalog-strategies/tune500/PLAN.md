# Plan: one best model per game length (2026-12-05, decided by Kayus)

The playing tick count can change during the competition, so we keep one tuned model per length
(50, 100, 250, 500) and use the one closest to the round's length.

## Who runs what

Final split (2026-12-05 23:35): Jerry does 50 and 100 on his own machine, Kayus does 250 and 500.

| length | who | state |
|---|---|---|
| 500 | Kayus | the seven bots are training |
| 250, then the 500 winner | Kayus | queued, starts by itself when the 500 training ends |
| 50 and 100 | **Jerry** | to do, locally |

## For Jerry: what to do

The same thing Kayus does for 500, for 50 and 100: find the best model for each. No code to write.
Needs Python 3.10+ and numpy. It is CPU simulation: a GPU does not help, more cores do.
Tried only briefly on a Mac. Run from the repo root:

```bash
git pull --rebase origin main
```

```bash
OMP_NUM_THREADS=1 PYTHONPATH=. python -u openspec/changes/catalog-strategies/tune500/tune_ticks.py --ticks 50,100 --workers $(python -c "import os; print(os.cpu_count())") 2>&1 | tee tune_ticks_50_100.log
```

If it stops, run the same command again: finished bots are skipped. About 25 minutes on 10 cores (estimate).
It is done when the line `BEST at 100 ticks: ...` appears. Then:

```bash
git add openspec/changes/catalog-strategies/tune500/results/t050 openspec/changes/catalog-strategies/tune500/results/t100 openspec/changes/catalog-strategies/tune500/best/ticks_050.json openspec/changes/catalog-strategies/tune500/best/ticks_100.json
```

```bash
git commit -m "tune500: best models for 50 and 100 ticks"
```

```bash
git pull --rebase origin main
```

```bash
git push origin main
```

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
