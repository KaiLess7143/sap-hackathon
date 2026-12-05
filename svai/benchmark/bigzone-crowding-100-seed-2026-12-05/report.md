# BigZoneFighter crowding study

- Games: 100 per scenario; 400 total.
- Lobby: 20 teams; 200 playing ticks; the same 100 seeds (20261400–20261499) are reused in every scenario.
- Workers: 4; elapsed: 73.2s (5.47 games/s).
- CUDA: NVIDIA GeForce GTX 1050 Ti used for summary mean/median/SD reductions (`cuda`); game engine and rule bots remained CPU-only.
- Strategies/parameters are unchanged. Copies are independent bot instances with the same rule configuration.
- Every scenario includes BigZoneFighter plus the previous top non-BigZone strategies, balanced across remaining seats: rival_reader, bargain_hunter, queue_jumper, sniper, monopoly_hunter.
- This is a fixed-parameter crowding evaluation, not training. Net worth = cash + inventory value + contract refund.

## BigZoneFighter by crowding level

| BigZone copies | Games | BigZone seats | Mean net worth | Median net worth | SD net worth | Mean cash | Mean rank | Seat wins | Games with a BigZone win | Qualified | Mean stores |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 100 | 419,916 | 389,601 | 149,899 | 413,778 | 9.10 | 4 | 4 | 100/100 (100%) | 1.18 |
| 5 | 100 | 500 | 369,161 | 322,139 | 125,201 | 363,962 | 10.17 | 23 | 23 | 500/500 (100%) | 1.10 |
| 10 | 100 | 1000 | 321,694 | 283,271 | 103,215 | 317,356 | 11.49 | 25 | 25 | 978/1000 (98%) | 1.01 |
| 15 | 100 | 1500 | 283,015 | 268,938 | 133,380 | 279,588 | 12.68 | 31 | 31 | 1180/1500 (79%) | 0.80 |

## Paired change from one BigZone copy

Each difference compares the per-game average of BigZone copies with the one-copy scenario on the same seed. Intervals are approximate 95% normal intervals over 100 paired games.

| BigZone copies | Paired games | Mean net worth change | Approx. 95% interval | Mean rank change | Approx. 95% interval |
|---:|---:|---:|---:|---:|---:|
| 5 | 100 | -50,755 | [-80,508, -21,002] | +1.07 | [+0.16, +1.99] |
| 10 | 100 | -98,222 | [-127,437, -69,007] | +2.39 | [+1.53, +3.24] |
| 15 | 100 | -136,901 | [-166,354, -107,447] | +3.58 | [+2.72, +4.44] |

## Results for the other high-performing bots

| BigZone copies | Bot | Seats | Mean net worth | Mean cash | Mean rank | Wins | Qualified |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | queue_jumper | 380 | 450,311 | 447,866 | 8.29 | 30 | 380/380 (100%) |
| 1 | rival_reader | 380 | 369,428 | 366,140 | 10.82 | 27 | 275/380 (72%) |
| 1 | monopoly_hunter | 380 | 362,552 | 360,083 | 11.09 | 7 | 380/380 (100%) |
| 1 | bargain_hunter | 380 | 341,881 | 339,414 | 11.80 | 17 | 268/380 (71%) |
| 1 | sniper | 380 | 333,996 | 331,528 | 12.01 | 15 | 268/380 (71%) |
| 5 | queue_jumper | 300 | 425,840 | 423,568 | 8.19 | 23 | 300/300 (100%) |
| 5 | bargain_hunter | 300 | 343,002 | 340,580 | 11.10 | 23 | 222/300 (74%) |
| 5 | rival_reader | 300 | 336,344 | 333,157 | 11.08 | 16 | 217/300 (72%) |
| 5 | sniper | 300 | 331,741 | 329,195 | 11.45 | 11 | 220/300 (73%) |
| 5 | monopoly_hunter | 300 | 323,193 | 320,896 | 11.97 | 4 | 300/300 (100%) |
| 10 | queue_jumper | 200 | 415,313 | 413,088 | 7.41 | 22 | 200/200 (100%) |
| 10 | rival_reader | 200 | 357,958 | 354,141 | 9.42 | 21 | 160/200 (80%) |
| 10 | bargain_hunter | 200 | 344,500 | 341,767 | 10.02 | 17 | 157/200 (78%) |
| 10 | sniper | 200 | 338,798 | 336,084 | 10.07 | 13 | 158/200 (79%) |
| 10 | monopoly_hunter | 200 | 322,269 | 319,712 | 11.07 | 2 | 200/200 (100%) |
| 15 | rival_reader | 100 | 518,942 | 512,568 | 3.22 | 29 | 100/100 (100%) |
| 15 | queue_jumper | 100 | 499,785 | 496,946 | 4.02 | 15 | 100/100 (100%) |
| 15 | sniper | 100 | 485,307 | 480,801 | 4.18 | 13 | 100/100 (100%) |
| 15 | bargain_hunter | 100 | 482,798 | 478,799 | 4.23 | 11 | 100/100 (100%) |
| 15 | monopoly_hunter | 100 | 379,197 | 375,624 | 8.42 | 1 | 100/100 (100%) |

![BigZoneFighter net worth and rank by clone count](crowding.png)

See `games.csv` for each seat/game and `records/` for full game records.
