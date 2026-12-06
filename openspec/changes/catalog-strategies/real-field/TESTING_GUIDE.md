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

## Correction after game 13 (a game the copies had not seen) — read this first

The 0.95 rank correlation below was **in sample**: the copies were adjusted against that same game.
On game 13 (`clones/heldout.py`, output in `clones/results/heldout_game13.txt`):

| check | result |
|---|---|
| copies built from game 13, ranking game 13 (method not adjusted for it) | rank correlation **0.58**, median error 31% |
| copies built from game 12, the 7 teams present in both games | rank correlation **0.04**, median error 31% |
| our `climber` among copies of game 13 | simulated 1.19M, real 1.10M |
| our `winner` (old rule) among copies of game 13 | simulated 1.34M, real **0.83M**, below 80% of the simulated games |

So the simulation compares two versions of a bot reasonably, but it does **not** predict a team's money
or place. Teams change their bots between games, and the copy does not react to us.

## Game 13 (practice base, 500 ticks, 20 teams; reservation price 64.3)

Engine replay: exact for all 20 teams, as in game 12.

| | top 4 (Diana 1, Diana 2, Andrei, Diana 3) | our two bots |
|---|---|---|
| stores | one of the best, 88-91k, plus one for 500-3,800 | 59k + 205; 351 + 249 |
| price, ticks 0-10 | 57-61 | 32-41 |
| price, ticks 10-60 | 40-46 | 33-35 |
| price, ticks 60-250 | 27-32 | 28-31 |
| price, from tick 400 | 40-42 | 39-41 |
| ticks with the shelf served | 100% | 96-100% |
| stock available / demand | 1.3-2.0 | 1.0-2.6 |
| contract length | 48-50 ticks, about 90% cancelled and replaced | 50 ticks, 26-33% cancelled |

The Diana teams also opened high in game 12 (about 54 in the first ticks). That opening high helps them is
a **hypothesis**; it has not been tested on its own.

## How to simulate more realistically

1. Keep the engine; it is exact on two games. Improve only the rivals.
2. After each recorded game: `gamedump.py FOLDER` (engine check), then
   `profiles.py FOLDER clones/profiles_game<N>.json`.
3. Test on the newest game **before** using it to adjust the copies, and report that number.
4. Not done yet: draw rivals from the profiles of all recorded games together (40+ behaviours), vary the
   copies' prices and aggressiveness more widely, and let some of them react to our price.
5. Report the spread over games (for example the 10th and 90th percentile), not one number.
6. Choose settings that are good in **every** field, not the best in one.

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
- The rank correlation 0.95 was reached after fixing the copies against that same game. The weakest
  teams still earn more as copies than they did (e.g. 24k real, 286k copied).
- Checked on one held-out game (13): see the correction at the top.
