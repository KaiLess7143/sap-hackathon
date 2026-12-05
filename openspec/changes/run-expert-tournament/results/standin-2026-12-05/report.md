# Expert tournament

Games: 20 (23.09 games/s). Reference: `rule:strong`. Interval: paired by seed vs the reference, 95%, t approximation. Rank: qualified teams first, then net worth (1 = best of 20).

## mixed

| participant | games | mean | sd | diff_vs_ref | diff_ci_low | diff_ci_high | qualification_rate | mean_rank | mean_stores |
|---|---|---|---|---|---|---|---|---|---|
| rule:strong | 20 | 30724 | 94860 | 0 | 0 | 0 | 1.0 | 15.8 | 1.45 |
| rule:adaptive | 20 | 84600 | 95384 | 53877 | -15824 | 123577 | 1.0 | 9.1 | 1.0 |
| rule:multi_supplier | 20 | 326807 | 73444 | 296083 | 243396 | 348770 | 1.0 | 2.0 | 1.05 |
| rule:dynamic_economist | 20 | 31574 | 48663 | 850 | -52022 | 53723 | 1.0 | 12.3 | 1.55 |
| rule:zone_portfolio | 20 | 36154 | 41376 | 5430 | -46426 | 57287 | 1.0 | 10.95 | 1.0 |

## Seat-group coverage (focus seats per participant and group)

| participant | group 0 | group 1 | group 2 | group 3 | group 4 |
|---|---|---|---|---|---|
| rule:adaptive | 4 | 4 | 4 | 4 | 4 |
| rule:dynamic_economist | 4 | 4 | 4 | 4 | 4 |
| rule:multi_supplier | 4 | 4 | 4 | 4 | 4 |
| rule:strong | 4 | 4 | 4 | 4 | 4 |
| rule:zone_portfolio | 4 | 4 | 4 | 4 | 4 |
