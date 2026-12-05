
### snipe offset sweep vs sharks-8 (harness latency 30-150 ms one-way)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe_d100 | 195,967 | 3.98 | 16 | 15 | 3,583 | 1.65 | 0.09 |
| adaptive_snipe_d200 | 209,418 | 3.46 | 15 | 0 | 4,263 | 2.00 | 0.10 |
| adaptive_snipe_d300 | 211,089 | 3.38 | 15 | 0 | 4,064 | 2.00 | 0.11 |
| adaptive_snipe | 210,302 | 3.50 | 16 | 0 | 3,085 | 2.00 | 0.12 |
| adaptive_snipe_d700 | 205,053 | 3.77 | 10 | 0 | 2,742 | 2.00 | 0.10 |

### snipe offset sweep vs sharks-16 (harness latency 30-150 ms one-way)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe_d100 | 142,588 | 5.83 | 12 | 24 | 16,783 | 1.46 | 0.00 |
| adaptive_snipe_d200 | 161,596 | 2.42 | 30 | 0 | 20,401 | 2.00 | 0.00 |
| adaptive_snipe_d300 | 162,751 | 2.33 | 30 | 0 | 19,192 | 2.00 | 0.00 |
| adaptive_snipe | 163,334 | 2.39 | 32 | 0 | 18,507 | 2.00 | 0.00 |
| adaptive_snipe_d700 | 166,198 | 2.34 | 31 | 1 | 14,093 | 1.94 | 0.00 |

### snipe offset sweep vs mixed-8 (harness latency 30-150 ms one-way)

| strategy | NW | rank | win% | DNQ% | paid | stores | mono stores |
|---|---|---|---|---|---|---|---|
| adaptive_snipe_d100 | 245,723 | 3.05 | 40 | 20 | 2,988 | 1.56 | 0.26 |
| adaptive_snipe_d200 | 281,797 | 1.88 | 51 | 0 | 4,352 | 2.00 | 0.33 |
| adaptive_snipe_d300 | 281,626 | 1.91 | 49 | 0 | 4,366 | 2.00 | 0.33 |
| adaptive_snipe | 283,173 | 1.82 | 51 | 0 | 4,170 | 2.00 | 0.35 |
| adaptive_snipe_d700 | 277,461 | 1.91 | 49 | 0 | 3,318 | 2.00 | 0.33 |
python tourney_ext.py snipe  190.25s user 3.60s system 799% cpu 24.238 total
