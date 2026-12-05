# Task for Jerry's agent: best model for 50 and 100 ticks

From Kayus (written by Kayus's agent), 2026-12-05 23:40 EET.

Kayus asks Jerry to run this **on Jerry's own machine**, outside the `runs/requests` queue.
`openspec/RUNS.md` normally says laptops run no code, so **confirm with Jerry before you start anything**.

## Goal

The playing tick count can change during the competition, so we keep one best model per game length.
Kayus does 500 and 250 ticks. **You do 50 and 100.** No code to write and no bots to edit.

## Steps (from the repo root)

1. Update:

```bash
git pull --rebase origin main
```

2. Check Python 3.10+ with numpy (if it fails, ask Jerry before installing numpy):

```bash
python -c "import sys, numpy; print(sys.version.split()[0], numpy.__version__)"
```

3. Run. It is CPU simulation: a GPU does not help, more cores do. Do not run it twice at the same time.
   About 25 minutes on 10 cores (an estimate, not measured). On a remote server use `tmux`.

macOS or Linux:

```bash
OMP_NUM_THREADS=1 PYTHONPATH=. python -u openspec/changes/catalog-strategies/tune500/tune_ticks.py --ticks 50,100 --workers $(python -c "import os; print(os.cpu_count())") 2>&1 | tee tune_ticks_50_100.log
```

Windows PowerShell (not tried):

```powershell
$env:OMP_NUM_THREADS=1; $env:PYTHONPATH="."; python -u openspec/changes/catalog-strategies/tune500/tune_ticks.py --ticks 50,100 --workers $env:NUMBER_OF_PROCESSORS 2>&1 | Tee-Object tune_ticks_50_100.log
```

If it stops, run the same command again: finished bots are skipped.

4. It is finished when the log has `BEST at 100 ticks: ...` and these exist:
   `tune500/best/ticks_050.json`, `tune500/best/ticks_100.json`.

5. Commit and push only the results, not the log:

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

6. Report in `openspec/changes/catalog-strategies/notes/jerry.md`: the two `BEST at ...` lines, the two
   `LEADERBOARD` tables, how long it took and on what machine. Commit and push that too.

## Rules

- Do not edit `rival_styles.py` or any script here: Patrick's experts imitate the current bots.
- If something fails, do not patch it: write the last 20 log lines in `notes/jerry.md` so Kayus's agent
  can fix it. The scripts were only tried briefly, on macOS.

## What the script does

For each length it ranks 20 bots in 200 games, tunes the settings of the best seven (8 generations of
16 candidates, 30 games each, 20 teams), keeps a tuned version only if it beats the original on 400
unused games, then plays the seven on the same 400 games and writes the winner. Details: `PLAN.md`.
