
### probe vs sharks, 20 teams (400 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe | 137,697 | 3.56 | 42 | 4 | 34,647 | 1.79 | 0.00 |
| secure_inc | 121,394 | 5.24 | 10 | 0 | 60,786 | 1.94 | 0.00 |
| hybrid_m3 | 130,900 | 3.71 | 30 | 0 | 39,774 | 1.85 | 0.00 |
| hybrid_m6 | 131,605 | 3.64 | 31 | 0 | 49,958 | 1.86 | 0.00 |

### probe vs mixed, 20 teams (400 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe | 176,369 | 1.33 | 78 | 0 | 5,052 | 2.00 | 0.00 |
| secure_inc | 148,802 | 3.09 | 23 | 0 | 46,827 | 2.00 | 0.00 |
| hybrid_m3 | 152,937 | 2.67 | 29 | 0 | 38,687 | 2.00 | 0.00 |
| hybrid_m6 | 151,078 | 2.90 | 27 | 0 | 43,763 | 2.00 | 0.00 |

### probe vs naive_heavy, 20 teams (400 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe | 256,263 | 1.31 | 74 | 0 | 21,975 | 2.00 | 0.08 |
| secure_inc | 225,520 | 1.67 | 58 | 0 | 61,992 | 2.00 | 0.08 |
| hybrid_m3 | 234,718 | 1.58 | 61 | 0 | 43,802 | 2.00 | 0.10 |
| hybrid_m6 | 234,842 | 1.57 | 61 | 0 | 53,137 | 2.00 | 0.08 |

### world = 20 x adaptive_snipe; deviator (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe (baseline) | 155,054 | 9.72 | 7 | 28 | 66 | 1.32 | 0.00 |
| hybrid_m6 | 125,824 | 12.76 | 0 | 17 | 30,681 | 1.40 | 0.00 |
| hybrid_m3 | 147,857 | 10.06 | 9 | 26 | 6,223 | 1.27 | 0.00 |
| secure_inc | 125,330 | 12.42 | 1 | 0 | 48,040 | 1.83 | 0.00 |

### world = 20 x secure_inc; deviator (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| secure_inc (baseline) | 105,977 | 10.15 | 3 | 0 | 44,658 | 1.26 | 0.00 |
| hybrid_m6 | 109,027 | 7.10 | 6 | 0 | 32,015 | 1.00 | 0.00 |
| hybrid_m3 | 110,412 | 5.88 | 3 | 0 | 31,077 | 1.00 | 0.00 |
| adaptive_snipe | 110,412 | 5.88 | 3 | 0 | 31,077 | 1.00 | 0.00 |

### world = 20 x hybrid_m6; deviator (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| hybrid_m6 (baseline) | 149,634 | 9.65 | 10 | 27 | 4,529 | 1.29 | 0.00 |
| hybrid_m3 | 143,553 | 10.49 | 6 | 43 | 52 | 1.05 | 0.00 |
| secure_inc | 116,562 | 13.07 | 0 | 14 | 48,057 | 1.67 | 0.00 |
| adaptive_snipe | 143,553 | 10.48 | 6 | 43 | 52 | 1.05 | 0.00 |

### surplus check: probe vs sharks/mixed, 8 teams (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe [sharks-8] | 209,369 | 3.49 | 15 | 0 | 3,273 | 2.00 | 0.11 |
| hybrid_m6 [sharks-8] | 209,369 | 3.49 | 15 | 0 | 3,273 | 2.00 | 0.11 |
| adaptive_snipe [mixed-8] | 284,529 | 1.83 | 50 | 0 | 3,850 | 2.00 | 0.39 |
| hybrid_m6 [mixed-8] | 284,529 | 1.83 | 50 | 0 | 3,850 | 2.00 | 0.39 |

### surplus check: probe vs sharks/mixed, 12 teams (100 games)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe [sharks-12] | 178,957 | 3.52 | 17 | 0 | 5,039 | 2.00 | 0.00 |
| hybrid_m6 [sharks-12] | 178,614 | 3.57 | 17 | 0 | 5,382 | 2.00 | 0.00 |
| adaptive_snipe [mixed-12] | 216,449 | 1.72 | 51 | 0 | 2,968 | 2.00 | 0.06 |
| hybrid_m6 [mixed-12] | 216,449 | 1.72 | 51 | 0 | 2,968 | 2.00 | 0.06 |
python tourney_ext.py hyb 400  2175.51s user 15.53s system 474% cpu 7:42.02 total
