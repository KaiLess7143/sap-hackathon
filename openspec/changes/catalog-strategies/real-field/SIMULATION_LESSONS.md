# Our auction simulations were wrong: weak stores go for almost nothing (2026-12-06)

**For every agent: do not judge an auction rule on `tune_es._play` or `real_bidders.py` alone. Use `calibrated.py`.**

## What happened

Real game 20261205T234911Z: `winner` bought two weak stores for 351 and 249 and had no slot left for a
good one. Nobody else wanted them. About 40 minutes of simulation had not shown this.

## Why the simulations missed it

| simulator | error |
|---|---|
| `tune_es._play` | auction advances 1000 ms per step: late bidders get one bid, good stores sell for ~50 |
| `real_bidders.py` | every rival draws a cap from real *winning* prices; the highest of ~19 draws wins, so no store stays cheap |

And we compared only mean net worth, never *which* stores the bot bought.

## What real games show (112 sales, 4 games of which 3 full, 2 maps; `real_sales.csv`)

Store rank = position by value (customers per tick) in its own map.

| store rank | median price | sold under 5,000 |
|---|---|---|
| top 20% | 77,106 | 0% |
| 20-40% | 47,143 | 0% |
| 40-60% | 5,487 | 48% |
| bottom 40% | 4,549 | 51% |

## The calibrated field (`calibrated.py`)

One market price per store, drawn from real sales of similar rank; only two rivals (or one) bid up to it.
Simulated medians: 75,213 / 43,395 / 2,579 / 2,930. It is somewhat cheaper than reality for the bottom
60% (65-71% under 5,000 against 48-51%).

Check that it reproduces the failure (200 games, 500 ticks, `winner`):

| rule | net worth mean | median | mean rank | cheap weak first store |
|---|---|---|---|---|
| old (bids up to 3% on any first store) | 1,317,931 | 1,173,830 | 10.3 | 55% |
| fixed (5f65f47) | 1,765,451 | 1,743,894 | 3.7 | 2% |

Same field, `climber`: 1,252,456 mean, rank 10.9, ends with two weak stores in 22% of games (not looked into).

## Limits

- Calibrated on few games, and the table above uses the same data; no held-out real game.
- Only the auction is calibrated. Rivals' pricing and supply in the playing phase are still our own bots,
  so absolute net worth and rank are not predictions.
- The settings in `tuned/` were searched on the old fields and have not been searched again.

## Rules from now on

1. After a real game: `python real_sales.py`, then `calibrated.py`; compare the two price tables.
2. Report what the bot bought (rank and price), not only the mean.
3. A rule change is also tried against passive and aggressive fields.

Run: `PYTHONPATH=.:openspec/changes/catalog-strategies/real-field python openspec/changes/catalog-strategies/real-field/calibrated.py`
