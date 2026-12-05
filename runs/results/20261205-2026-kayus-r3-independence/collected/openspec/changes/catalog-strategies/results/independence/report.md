# Strategy independence

**Kept strategies (expert count): 13**

`two_store`, `bargain_hunter`, `queue_jumper`, `sniper`, `value`, `bigzone_fighter`, `rival_reader`, `monopoly_hunter`, `adaptive_snipe`, `margin_shield`, `secure_first`, `cash_fortress`, `lean_jit`

## Merged

- `champion` into `two_store` (differs in 18%)
- `adaptive_inc` into `value` (differs in 5%)
- `value_aggr` into `value` (differs in 26%)
- `dnq_guard` into `two_store` (differs in 24%)

## Results (20 seeds per field, 440 compared states)

| bot | mean | rules field | sd | qualified | stores | catalog field | sd | qualified | stores |
|---|---|---|---|---|---|---|---|---|---|
| two_store | 338212 | 439670 | 72770 | 100% | 2.00 | 236755 | 42182 | 100% | 1.85 |
| bargain_hunter | 316268 | 471160 | 73942 | 100% | 2.00 | 161377 | 100873 | 40% | 0.55 |
| queue_jumper | 295515 | 377548 | 92500 | 100% | 1.55 | 213482 | 58218 | 100% | 1.30 |
| champion | 293454 | 382381 | 91202 | 100% | 1.55 | 204527 | 56636 | 100% | 1.30 |
| sniper | 280434 | 452688 | 80492 | 100% | 2.00 | 108179 | 20137 | 15% | 0.15 |
| value | 277039 | 353708 | 70422 | 100% | 1.60 | 200370 | 45033 | 100% | 1.70 |
| bigzone_fighter | 273684 | 381390 | 98423 | 100% | 1.80 | 165979 | 51797 | 100% | 1.10 |
| rival_reader | 270454 | 380602 | 89269 | 100% | 1.55 | 160305 | 74355 | 55% | 0.70 |
| monopoly_hunter | 264668 | 345329 | 85099 | 100% | 1.55 | 184007 | 50164 | 100% | 1.30 |
| adaptive_snipe | 253034 | 344956 | 99482 | 100% | 1.70 | 161111 | 74900 | 55% | 0.70 |
| margin_shield | 248502 | 321053 | 76375 | 100% | 1.55 | 175952 | 45987 | 100% | 1.30 |
| secure_first | 244709 | 296769 | 45759 | 100% | 1.10 | 192649 | 43667 | 100% | 1.35 |
| adaptive_inc | 242888 | 285407 | 68285 | 100% | 1.25 | 200370 | 45033 | 100% | 1.70 |
| value_aggr | 235562 | 312702 | 86508 | 100% | 1.30 | 158422 | 46247 | 100% | 1.40 |
| cash_fortress | 210378 | 251861 | 77000 | 100% | 1.00 | 168894 | 31818 | 100% | 1.00 |
| dnq_guard | 205668 | 249902 | 74357 | 100% | 1.05 | 161435 | 74702 | 60% | 0.70 |
| lean_jit | 97509 | 115797 | 17478 | 100% | 1.55 | 79221 | 15313 | 100% | 1.30 |

Action difference and paired win rate for every pair are in `pairs.csv`.
