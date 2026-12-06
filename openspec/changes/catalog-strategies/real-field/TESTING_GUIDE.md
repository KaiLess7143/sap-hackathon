# How to test a bot so the result means something (for Jerry and Patrick's agents)

Written 2026-12-06 by Kayus's agent. Background: `SIMULATION_LESSONS.md`.

## What we learned

1. **The engine is right.** Replaying a real recorded game (all prices, contracts, cancels and auction
   prices) through `bot/training/simulator/engine.py` gives the server's revenue and net worth to the
   coin for all 20 teams. If a simulation differs from reality, the **rivals** are wrong.
2. **Weak stores go for almost nothing**; our old rivals bid on everything (and `tune_es._play` steps the
   auction by 1 s, so late bidders get one bid and good stores sell for ~50).
3. **A mean hides failures.** `winner` filled both slots with weak stores; the mean did not show it.
4. **What the best teams did** (game 12, 500 ticks, one game only): price about 28-33 mid-game and 35-41
   at the end (reservation price 61.7), shelf served in 99-100% of ticks with 1-2.8 times the demand
   available, contracts of 50 ticks cancelled and replaced very often, supplier premium 0-2, most bid in
   the last second. Our old bots there served only 47-53% of ticks.

## Use these, not the old tests

All from the repo root, python with numpy and pyyaml (`bot/training/.venv/bin/python` on Kayus's Mac).

| script | what it answers |
|---|---|
| `clones/fields.py` | how a bot does in 4 fields: the 20 real teams copied, the same copies on other maps, only the 8 best teams, a calibrated auction market |
| `clones/clones.py` | do the copies still rank like the real teams? (rank correlation 0.95) |
| `calibrated.py` | auction prices by store rank, real against simulated |
| `clones/tune.py --bot X` | settings search over the 4 fields, checked on unused games, nothing applied |

```bash
python -B -I openspec/changes/catalog-strategies/real-field/clones/fields.py --games 100 --bots winner,climber
```

About 8 games per second with 4 workers on a 10-core Mac. `--bots` takes any name in `STYLES`, or
`copy:<team name>` to play as a real team did.

## Rules for a test

1. Same seeds for every candidate; compare differences, not two separate means.
2. Report net worth, rank and top-3 share **per field**. A change that helps in one field and hurts in
   another is not an improvement yet.
3. Also report what was bought (store rank, price) and the share of ticks with an empty shelf.
4. Check on games not used while tuning.
5. A rule gets its own test case for the situation it exists for (e.g. "nobody else bids").
6. After every real game: add it and re-check the copies.

## Adding a real game

With a full recording (folder with `db/*.csv`, `game.json`, `stores_by_tick.csv`):

```bash
python -I openspec/changes/catalog-strategies/real-field/clones/gamedump.py FOLDER
```

```bash
python -I openspec/changes/catalog-strategies/real-field/clones/profiles.py FOLDER
```

The first checks the engine against the game, the second rewrites `clones/profiles.json`
(it replaces the profiles, it does not yet merge several games). With only our bots' live logs:
`real_sales.py` adds the auction prices. Raw recordings are not committed.

## Limits

- The copies come from **one** game, so scores against them are optimistic about what we know.
- A copy follows its team's price by game stage and rating; it does not react to us.
- Rank correlation 0.95 was reached after fixing the copies against that same game. The weakest
  teams still earn more as copies than they did (e.g. 24k real, 286k copied).
- Nothing here is checked on a held-out real game yet.
