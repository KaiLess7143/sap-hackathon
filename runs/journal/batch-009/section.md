## Batch 9 (games 161-200)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:bargain_hunter | 10 | 448,292 | 468,276 | 6.8 | 1 | 8 |
| rule:sniper | 23 | 437,762 | 426,431 | 7.3 | 5 | 17 |
| rule:rival_reader | 17 | 419,603 | 324,934 | 5.8 | 1 | 17 |
| rule:dnq_guard | 17 | 409,624 | 453,831 | 7.3 | 2 | 15 |
| rule:adaptive_snipe | 17 | 377,139 | 299,279 | 7.1 | 2 | 16 |
| rule:adaptive_inc | 18 | 371,912 | 319,153 | 6.2 | 2 | 18 |
| rule:two_store | 150 | 366,140 | 319,196 | 6.0 | 20 | 150 |
| rule:bigzone_fighter | 13 | 365,250 | 337,069 | 6.6 | 1 | 13 |
| rule:value | 13 | 357,893 | 305,184 | 7.1 | 1 | 13 |
| rule:monopoly_hunter | 12 | 351,960 | 257,818 | 9.2 | 1 | 12 |
| rule:queue_jumper | 18 | 347,273 | 282,986 | 6.9 | 2 | 18 |
| rule:champion | 13 | 307,017 | 267,336 | 8.4 | 0 | 13 |
| rule:secure_first | 15 | 289,383 | 236,246 | 8.9 | 0 | 15 |
| rule:margin_shield | 10 | 283,387 | 225,110 | 9.3 | 1 | 10 |
| rule:value_aggr | 16 | 276,656 | 238,430 | 10.2 | 1 | 16 |
| expert:r5_work/bc/two_store/bc.pt | 110 | 253,464 | 239,340 | 7.8 | 0 | 110 |
| rule:cash_fortress | 15 | 217,499 | 278,327 | 11.4 | 0 | 15 |
| rule:multi_supplier | 29 | 186,398 | 155,579 | 11.7 | 0 | 29 |
| rule:lean_jit | 17 | 171,625 | 151,963 | 12.9 | 0 | 17 |
| rule:dynamic_economist | 32 | 89,598 | 50,480 | 15.1 | 0 | 32 |
| rule:supplier_hoarder | 33 | 88,338 | 63,228 | 14.2 | 0 | 33 |
| rule:adaptive | 35 | 62,769 | 30,788 | 15.9 | 0 | 35 |
| rule:zone_portfolio | 18 | 62,607 | 43,098 | 15.4 | 0 | 18 |
| rule:price_cutter | 24 | 57,000 | 27,840 | 17.0 | 0 | 24 |
| rule:conservative_investor | 33 | 56,547 | 35,090 | 16.8 | 0 | 33 |
| rule:fast_adaptive | 18 | 53,984 | 37,369 | 15.6 | 0 | 18 |
| rule:sloppy | 8 | 48,475 | 47,398 | 15.0 | 0 | 8 |
| rule:strong | 35 | 44,931 | 32,960 | 17.2 | 0 | 35 |
| rule:high_bidder | 31 | 18,468 | 334 | 18.7 | 0 | 31 |

![net worth per bot](journal/batch-009/boxplot.png)

![net worth over ticks](journal/batch-009/networth.png)

### Map (seed 40003, mixed)

![store owners](journal/batch-009/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:bargain_hunter | 1.2 | 366 | 4.7 | 36,497 | 0.29 | 36,206 | 1.95 | Lantern Carriers 37%, Mirage Caravan 29%, Sandfire Spice Company 28% | 52.1 | 90% | 19.4 |
| rule:sniper | 1.3 | 338 | 9.8 | 40,654 | 0.17 | 19,471 | 1.95 | Lantern Carriers 35%, Mirage Caravan 34%, Sandfire Spice Company 23% | 54.5 | 90% | 19.2 |
| rule:rival_reader | 1.4 | 371 | 4.3 | 32,885 | 0.40 | 38,982 | 1.76 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 20% | 59.4 | 91% | 19.2 |
| rule:dnq_guard | 1.3 | 365 | 3.8 | 30,528 | 0.39 | 35,087 | 1.95 | Lantern Carriers 36%, Mirage Caravan 32%, Sandfire Spice Company 24% | 50.8 | 90% | 19.3 |
| rule:adaptive_snipe | 1.2 | 341 | 3.8 | 31,389 | 0.38 | 39,206 | 1.82 | Mirage Caravan 36%, Lantern Carriers 30%, Sandfire Spice Company 30% | 54.4 | 1% | 18.8 |
| rule:adaptive_inc | 1.1 | 383 | 26.3 | 25,516 | 0.10 | 67,500 | 1.82 | Mirage Caravan 38%, Lantern Carriers 35%, Sandfire Spice Company 24% | 62.3 | 1% | 18.8 |
| rule:two_store | 1.1 | 361 | 1.7 | 56,487 | 0.70 | 69,612 | 1.98 | Lantern Carriers 39%, Mirage Caravan 39%, Sandfire Spice Company 19% | 50.3 | 45% | 18.6 |
| rule:bigzone_fighter | 1.1 | 380 | 2.1 | 47,906 | 0.61 | 69,794 | 1.63 | Lantern Carriers 38%, Mirage Caravan 35%, Sandfire Spice Company 14% | 81.9 | 92% | 18.1 |
| rule:value | 1.2 | 360 | 30.8 | 28,310 | 0.09 | 62,667 | 1.82 | Mirage Caravan 41%, Lantern Carriers 30%, Sandfire Spice Company 23% | 52.1 | 1% | 19.1 |
| rule:monopoly_hunter | 1.2 | 360 | 4.2 | 46,115 | 0.39 | 52,623 | 2.22 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 28% | 42.2 | 90% | 19.1 |
| rule:queue_jumper | 1.1 | 352 | 3.8 | 45,400 | 0.34 | 62,938 | 2.01 | Sandfire Spice Company 92%, Mirage Caravan 8% | 49.4 | 91% | 19.3 |
| rule:champion | 1.2 | 355 | 3.5 | 50,706 | 0.37 | 61,407 | 1.96 | Lantern Carriers 37%, Mirage Caravan 33%, Sandfire Spice Company 24% | 41.5 | 90% | 19.2 |
| rule:secure_first | 1.0 | 367 | 1.0 | 85,000 | 1.00 | 85,000 | 1.94 | Mirage Caravan 41%, Lantern Carriers 38%, Sandfire Spice Company 18% | 48.7 | 90% | 18.7 |
| rule:margin_shield | 1.3 | 372 | 5.5 | 43,773 | 0.28 | 54,572 | 2.34 | Mirage Caravan 47%, Lantern Carriers 30%, Sandfire Spice Company 21% | 38.6 | 90% | 19.3 |
| rule:value_aggr | 1.0 | 331 | 23.0 | 19,018 | 0.10 | 75,134 | 1.82 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 25% | 47.3 | 1% | 18.8 |
| expert:r5_work/bc/two_store/bc.pt | 1.2 | 358 | 9.9 | 60,352 | 0.22 | 81,374 | 2.01 | Mirage Caravan 47%, Lantern Carriers 37%, Sandfire Spice Company 17% | 69.1 | 29% | 19.2 |
| rule:cash_fortress | 1.0 | 361 | 2.7 | 28,540 | 0.47 | 49,509 | 2.17 | Mirage Caravan 38%, Lantern Carriers 34%, Sandfire Spice Company 23% | 31.3 | 91% | 18.7 |
| rule:multi_supplier | 1.1 | 354 | 20.2 | 46,938 | 0.10 | 48,869 | 2.04 | Sandfire Spice Company 35%, Mirage Caravan 35%, Lantern Carriers 30% | 35.3 | 0% | 20.0 |
| rule:lean_jit | 1.2 | 370 | 4.2 | 49,886 | 0.33 | 60,943 | 1.96 | Lantern Carriers 39%, Mirage Caravan 24%, Saltglass Supply Cooperative 15% | 453.5 | 0% | 3.0 |
| rule:dynamic_economist | 1.4 | 356 | 26.6 | 44,812 | 0.09 | 49,766 | 1.78 | Sandfire Spice Company 100% | 14.5 | 0% | 20.0 |
| rule:supplier_hoarder | 1.6 | 369 | 22.7 | 43,933 | 0.17 | 39,792 | 2.06 | Sandfire Spice Company 82%, Mirage Caravan 18% | 17.7 | 0% | 20.0 |
| rule:adaptive | 1.1 | 345 | 16.6 | 46,572 | 0.14 | 49,790 | 2.04 | Sandfire Spice Company 90%, Mirage Caravan 10% | 7.1 | 0% | 20.0 |
| rule:zone_portfolio | 1.1 | 343 | 34.9 | 63,555 | 0.08 | 60,769 | 1.79 | Sandfire Spice Company 100% | 11.6 | 0% | 20.0 |
| rule:price_cutter | 1.3 | 364 | 20.8 | 44,248 | 0.12 | 43,093 | 1.32 | Sandfire Spice Company 77%, Mirage Caravan 23% | 5.8 | 0% | 20.0 |
| rule:conservative_investor | 1.1 | 350 | 22.8 | 42,231 | 0.08 | 49,418 | 1.78 | Sandfire Spice Company 100% | 8.6 | 0% | 20.0 |
| rule:fast_adaptive | 1.4 | 348 | 44.6 | 57,499 | 0.09 | 52,709 | 1.79 | Sandfire Spice Company 100% | 15.9 | 0% | 20.0 |
| rule:sloppy | 1.0 | 361 | 14.9 | 42,437 | 0.13 | 51,525 | 2.06 | - | 0.0 | 0% | - |
| rule:strong | 1.4 | 366 | 25.4 | 41,467 | 0.12 | 39,619 | 2.06 | Sandfire Spice Company 74%, Mirage Caravan 26% | 3.7 | 0% | 20.0 |
| rule:high_bidder | 1.3 | 359 | 28.6 | 53,754 | 0.10 | 53,649 | 2.06 | Sandfire Spice Company 55%, Mirage Caravan 45% | 1.9 | 0% | 20.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:bargain_hunter leads with mean net worth 448,292 and 1 wins in 10 seats, 2% above rule:sniper.
rule:high_bidder is last (mean 18,468, mean rank 18.7); 4 bots had seats that ended with no store.
