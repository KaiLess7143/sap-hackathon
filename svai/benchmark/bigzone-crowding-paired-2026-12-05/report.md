# BigZoneFighter crowding study

- Games: 20 per scenario; 80 total.
- Lobby: 20 teams; 200 playing ticks; the same 20 seeds (20261300–20261319) are reused in every scenario.
- Workers: 4; elapsed: 14.7s (5.43 games/s).
- Strategies/parameters are unchanged. Copies are independent bot instances with the same rule configuration.
- Every scenario includes BigZoneFighter plus the previous top non-BigZone strategies, balanced across remaining seats: rival_reader, bargain_hunter, queue_jumper, sniper, monopoly_hunter.
- This is a fixed-parameter crowding evaluation, not training. Net worth = cash + inventory value + contract refund.

## BigZoneFighter by crowding level

| BigZone copies | Games | BigZone seats | Mean net worth | Median net worth | SD net worth | Mean cash | Mean rank | Seat wins | Games with a BigZone win | Qualified | Mean stores |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 20 | 20 | 404,075 | 388,754 | 119,629 | 398,284 | 9.70 | 0 | 0 | 20/20 (100%) | 1.10 |
| 5 | 20 | 100 | 364,713 | 309,739 | 125,708 | 359,779 | 10.46 | 4 | 4 | 100/100 (100%) | 1.08 |
| 10 | 20 | 200 | 318,591 | 281,722 | 104,699 | 314,340 | 11.59 | 4 | 4 | 193/200 (96%) | 0.99 |
| 15 | 20 | 300 | 284,899 | 272,227 | 131,362 | 281,447 | 12.64 | 5 | 5 | 235/300 (78%) | 0.80 |

## Paired change from one BigZone copy

Each difference compares the per-game average of BigZone copies with the one-copy scenario on the same seed. Intervals are approximate 95% normal intervals over 20 paired games.

| BigZone copies | Paired games | Mean net worth change | Approx. 95% interval | Mean rank change | Approx. 95% interval |
|---:|---:|---:|---:|---:|---:|
| 5 | 20 | -39,361 | [-91,855, +13,132] | +0.76 | [-0.85, +2.37] |
| 10 | 20 | -85,484 | [-137,637, -33,330] | +1.89 | [+0.23, +3.55] |
| 15 | 20 | -119,175 | [-170,387, -67,963] | +2.94 | [+1.32, +4.55] |

## Results for the other high-performing bots

| BigZone copies | Bot | Seats | Mean net worth | Mean cash | Mean rank | Wins | Qualified |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | queue_jumper | 76 | 418,793 | 416,505 | 9.20 | 4 | 76/76 (100%) |
| 1 | rival_reader | 76 | 374,087 | 370,722 | 10.46 | 5 | 55/76 (72%) |
| 1 | sniper | 76 | 359,632 | 357,077 | 11.39 | 6 | 53/76 (70%) |
| 1 | monopoly_hunter | 76 | 355,039 | 352,940 | 11.33 | 0 | 76/76 (100%) |
| 1 | bargain_hunter | 76 | 353,860 | 351,183 | 11.61 | 5 | 53/76 (70%) |
| 5 | queue_jumper | 60 | 418,509 | 416,125 | 8.85 | 7 | 60/60 (100%) |
| 5 | sniper | 60 | 374,002 | 371,146 | 9.55 | 3 | 51/60 (85%) |
| 5 | monopoly_hunter | 60 | 338,409 | 336,137 | 11.72 | 2 | 60/60 (100%) |
| 5 | bargain_hunter | 60 | 323,952 | 321,665 | 11.68 | 3 | 43/60 (72%) |
| 5 | rival_reader | 60 | 317,225 | 314,219 | 11.60 | 1 | 39/60 (65%) |
| 10 | queue_jumper | 40 | 440,325 | 438,377 | 6.67 | 5 | 40/40 (100%) |
| 10 | sniper | 40 | 356,285 | 353,381 | 9.65 | 2 | 35/40 (88%) |
| 10 | bargain_hunter | 40 | 353,811 | 351,171 | 9.38 | 4 | 29/40 (72%) |
| 10 | rival_reader | 40 | 350,548 | 346,843 | 9.62 | 4 | 34/40 (85%) |
| 10 | monopoly_hunter | 40 | 306,626 | 304,163 | 12.12 | 1 | 40/40 (100%) |
| 15 | rival_reader | 20 | 540,891 | 534,081 | 2.40 | 8 | 20/20 (100%) |
| 15 | sniper | 20 | 484,360 | 479,905 | 4.35 | 1 | 20/20 (100%) |
| 15 | queue_jumper | 20 | 476,678 | 474,150 | 4.95 | 4 | 20/20 (100%) |
| 15 | bargain_hunter | 20 | 465,794 | 461,716 | 4.65 | 1 | 20/20 (100%) |
| 15 | monopoly_hunter | 20 | 380,968 | 378,094 | 8.40 | 1 | 20/20 (100%) |

![BigZoneFighter net worth and rank by clone count](crowding.png)

See `games.csv` for each seat/game and `records/` for full game records.
