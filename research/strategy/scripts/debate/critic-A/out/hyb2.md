
### probe vs sharks, 20 teams (400 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| hybrid_all_m0 | 131,616 | 3.56 | 33 | 0 | 40,167 | 1.86 | 0.00 |
| hybrid_all_m3 | 131,040 | 3.64 | 30 | 0 | 43,985 | 1.88 | 0.00 |

### probe vs mixed, 20 teams (400 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| hybrid_all_m0 | 152,643 | 2.70 | 29 | 0 | 39,084 | 2.00 | 0.00 |
| hybrid_all_m3 | 152,289 | 2.72 | 30 | 0 | 39,616 | 2.00 | 0.00 |

### probe vs naive_heavy, 20 teams (400 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| hybrid_all_m0 | 234,718 | 1.58 | 61 | 0 | 43,802 | 2.00 | 0.10 |
| hybrid_all_m3 | 234,718 | 1.58 | 61 | 0 | 43,802 | 2.00 | 0.10 |

### world = 20 x adaptive_snipe; deviator (200 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe (baseline) | 154,743 | 9.73 | 6 | 29 | 66 | 1.33 | 0.00 |
| hybrid_all_m0 | 152,460 | 9.87 | 4 | 0 | 13,622 | 1.65 | 0.00 |
| hybrid_all_m3 | 149,138 | 10.51 | 3 | 0 | 14,778 | 1.62 | 0.00 |

### world = 20 x secure_inc; deviator (200 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| secure_inc (baseline) | 105,834 | 10.16 | 4 | 0 | 44,409 | 1.25 | 0.00 |
| hybrid_all_m0 | 109,906 | 6.18 | 2 | 0 | 30,767 | 1.00 | 0.00 |
| hybrid_all_m3 | 109,906 | 6.18 | 2 | 0 | 30,767 | 1.00 | 0.00 |

### world = 20 x hybrid_all_m3; deviator (200 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| hybrid_all_m3 (baseline) | 146,261 | 9.80 | 3 | 28 | 6,314 | 1.31 | 0.00 |
| hybrid_all_m0 | 146,944 | 10.06 | 5 | 36 | 71 | 1.16 | 0.00 |

### other team counts (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe [sharks-8] | 209,369 | 3.49 | 15 | 0 | 3,273 | 2.00 | 0.11 |
| hybrid_all_m3 [sharks-8] | 209,369 | 3.49 | 15 | 0 | 3,273 | 2.00 | 0.11 |
| adaptive_snipe [mixed-8] | 284,529 | 1.83 | 50 | 0 | 3,850 | 2.00 | 0.39 |
| hybrid_all_m3 [mixed-8] | 284,529 | 1.83 | 50 | 0 | 3,850 | 2.00 | 0.39 |

### other team counts (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe [sharks-12] | 178,957 | 3.52 | 17 | 0 | 5,039 | 2.00 | 0.00 |
| hybrid_all_m3 [sharks-12] | 178,957 | 3.52 | 17 | 0 | 5,039 | 2.00 | 0.00 |
| adaptive_snipe [mixed-12] | 216,449 | 1.72 | 51 | 0 | 2,968 | 2.00 | 0.06 |
| hybrid_all_m3 [mixed-12] | 216,449 | 1.72 | 51 | 0 | 2,968 | 2.00 | 0.06 |

### other team counts (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe [sharks-16] | 164,647 | 2.32 | 34 | 0 | 18,694 | 2.00 | 0.00 |
| hybrid_all_m3 [sharks-16] | 142,712 | 4.03 | 12 | 0 | 40,822 | 2.00 | 0.00 |
| adaptive_snipe [mixed-16] | 193,683 | 1.18 | 84 | 0 | 3,905 | 2.00 | 0.00 |
| hybrid_all_m3 [mixed-16] | 190,822 | 1.20 | 82 | 0 | 5,964 | 2.00 | 0.00 |
python tourney_ext.py hyb2 400  2083.80s user 16.53s system 457% cpu 7:38.74 total
