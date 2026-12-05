## Batch 8 (games 141-160)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:bargain_hunter | 10 | 448,292 | 468,276 | 6.8 | 1 | 8 |
| rule:sniper | 23 | 437,762 | 426,431 | 7.3 | 5 | 17 |
| rule:rival_reader | 17 | 419,603 | 324,934 | 5.8 | 1 | 17 |
| rule:dnq_guard | 17 | 409,624 | 453,831 | 7.3 | 2 | 15 |
| rule:adaptive_snipe | 17 | 377,139 | 299,279 | 7.1 | 2 | 16 |
| rule:adaptive_inc | 18 | 371,912 | 319,153 | 6.2 | 2 | 18 |
| rule:bigzone_fighter | 13 | 365,250 | 337,069 | 6.6 | 1 | 13 |
| rule:value | 13 | 357,893 | 305,184 | 7.1 | 1 | 13 |
| rule:monopoly_hunter | 12 | 351,960 | 257,818 | 9.2 | 1 | 12 |
| rule:queue_jumper | 18 | 347,273 | 282,986 | 6.9 | 2 | 18 |
| rule:two_store | 40 | 330,511 | 304,550 | 7.5 | 0 | 40 |
| rule:champion | 13 | 307,017 | 267,336 | 8.4 | 0 | 13 |
| rule:secure_first | 15 | 289,383 | 236,246 | 8.9 | 0 | 15 |
| rule:margin_shield | 10 | 283,387 | 225,110 | 9.3 | 1 | 10 |
| rule:value_aggr | 16 | 276,656 | 238,430 | 10.2 | 1 | 16 |
| rule:cash_fortress | 15 | 217,499 | 278,327 | 11.4 | 0 | 15 |
| rule:lean_jit | 17 | 171,625 | 151,963 | 12.9 | 0 | 17 |
| rule:multi_supplier | 11 | 147,729 | 73,360 | 13.5 | 0 | 11 |
| rule:supplier_hoarder | 15 | 55,134 | 45,273 | 15.4 | 0 | 15 |
| rule:dynamic_economist | 14 | 55,009 | 48,076 | 16.9 | 0 | 14 |
| rule:adaptive | 17 | 52,334 | 30,788 | 16.6 | 0 | 17 |
| rule:sloppy | 8 | 48,475 | 47,398 | 15.0 | 0 | 8 |
| rule:strong | 17 | 37,270 | 34,490 | 17.1 | 0 | 17 |
| rule:price_cutter | 6 | 37,029 | 35,738 | 17.5 | 0 | 6 |
| rule:high_bidder | 13 | 33,643 | 33,738 | 17.9 | 0 | 13 |
| rule:conservative_investor | 15 | 18,208 | 238 | 18.5 | 0 | 15 |

![net worth per bot](journal/batch-008/boxplot.png)

![net worth over ticks](journal/batch-008/networth.png)

### Map (seed 20010, datagen:two_store)

![store owners](journal/batch-008/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:bargain_hunter | 1.2 | 366 | 4.7 | 36,497 | 0.29 | 36,206 | 1.95 | Lantern Carriers 37%, Mirage Caravan 29%, Sandfire Spice Company 28% | 52.1 | 90% | 19.4 |
| rule:sniper | 1.3 | 338 | 9.8 | 40,654 | 0.17 | 19,471 | 1.95 | Lantern Carriers 35%, Mirage Caravan 34%, Sandfire Spice Company 23% | 54.5 | 90% | 19.2 |
| rule:rival_reader | 1.4 | 371 | 4.3 | 32,885 | 0.40 | 38,982 | 1.76 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 20% | 59.4 | 91% | 19.2 |
| rule:dnq_guard | 1.3 | 365 | 3.8 | 30,528 | 0.39 | 35,087 | 1.95 | Lantern Carriers 36%, Mirage Caravan 32%, Sandfire Spice Company 24% | 50.8 | 90% | 19.3 |
| rule:adaptive_snipe | 1.2 | 341 | 3.8 | 31,389 | 0.38 | 39,206 | 1.82 | Mirage Caravan 36%, Lantern Carriers 30%, Sandfire Spice Company 30% | 54.4 | 1% | 18.8 |
| rule:adaptive_inc | 1.1 | 383 | 26.3 | 25,516 | 0.10 | 67,500 | 1.82 | Mirage Caravan 38%, Lantern Carriers 35%, Sandfire Spice Company 24% | 62.3 | 1% | 18.8 |
| rule:bigzone_fighter | 1.1 | 380 | 2.1 | 47,906 | 0.61 | 69,794 | 1.63 | Lantern Carriers 38%, Mirage Caravan 35%, Sandfire Spice Company 14% | 81.9 | 92% | 18.1 |
| rule:value | 1.2 | 360 | 30.8 | 28,310 | 0.09 | 62,667 | 1.82 | Mirage Caravan 41%, Lantern Carriers 30%, Sandfire Spice Company 23% | 52.1 | 1% | 19.1 |
| rule:monopoly_hunter | 1.2 | 360 | 4.2 | 46,115 | 0.39 | 52,623 | 2.22 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 28% | 42.2 | 90% | 19.1 |
| rule:queue_jumper | 1.1 | 352 | 3.8 | 45,400 | 0.34 | 62,938 | 2.01 | Sandfire Spice Company 92%, Mirage Caravan 8% | 49.4 | 91% | 19.3 |
| rule:two_store | 1.1 | 356 | 3.3 | 44,851 | 0.39 | 69,626 | 1.97 | Mirage Caravan 40%, Lantern Carriers 30%, Sandfire Spice Company 26% | 49.9 | 45% | 18.7 |
| rule:champion | 1.2 | 355 | 3.5 | 50,706 | 0.37 | 61,407 | 1.96 | Lantern Carriers 37%, Mirage Caravan 33%, Sandfire Spice Company 24% | 41.5 | 90% | 19.2 |
| rule:secure_first | 1.0 | 367 | 1.0 | 85,000 | 1.00 | 85,000 | 1.94 | Mirage Caravan 41%, Lantern Carriers 38%, Sandfire Spice Company 18% | 48.7 | 90% | 18.7 |
| rule:margin_shield | 1.3 | 372 | 5.5 | 43,773 | 0.28 | 54,572 | 2.34 | Mirage Caravan 47%, Lantern Carriers 30%, Sandfire Spice Company 21% | 38.6 | 90% | 19.3 |
| rule:value_aggr | 1.0 | 331 | 23.0 | 19,018 | 0.10 | 75,134 | 1.82 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 25% | 47.3 | 1% | 18.8 |
| rule:cash_fortress | 1.0 | 361 | 2.7 | 28,540 | 0.47 | 49,509 | 2.17 | Mirage Caravan 38%, Lantern Carriers 34%, Sandfire Spice Company 23% | 31.3 | 91% | 18.7 |
| rule:lean_jit | 1.2 | 370 | 4.2 | 49,886 | 0.33 | 60,943 | 1.96 | Lantern Carriers 39%, Mirage Caravan 24%, Saltglass Supply Cooperative 15% | 453.5 | 0% | 3.0 |
| rule:multi_supplier | 1.2 | 342 | 24.5 | 49,270 | 0.12 | 47,156 | 2.01 | Sandfire Spice Company 35%, Mirage Caravan 34%, Lantern Carriers 31% | 39.0 | 0% | 20.0 |
| rule:supplier_hoarder | 1.8 | 373 | 30.2 | 44,845 | 0.17 | 34,422 | 2.06 | Sandfire Spice Company 92%, Mirage Caravan 8% | 19.8 | 0% | 20.0 |
| rule:dynamic_economist | 1.0 | 354 | 22.2 | 43,815 | 0.08 | 70,658 | 1.77 | Sandfire Spice Company 100% | 8.9 | 0% | 20.0 |
| rule:adaptive | 1.1 | 344 | 19.4 | 46,970 | 0.12 | 48,559 | 2.01 | Sandfire Spice Company 100% | 1.8 | 0% | 20.0 |
| rule:sloppy | 1.0 | 361 | 14.9 | 42,437 | 0.13 | 51,525 | 2.06 | - | 0.0 | 0% | - |
| rule:strong | 1.7 | 361 | 28.3 | 39,079 | 0.16 | 36,773 | 2.06 | - | 0.0 | 0% | - |
| rule:price_cutter | 1.7 | 364 | 24.2 | 43,855 | 0.18 | 37,783 | 1.28 | - | 0.0 | 0% | - |
| rule:high_bidder | 1.1 | 363 | 41.1 | 57,343 | 0.07 | 61,617 | 2.06 | - | 0.0 | 0% | - |
| rule:conservative_investor | 1.1 | 345 | 27.7 | 41,395 | 0.07 | 48,429 | 1.75 | Sandfire Spice Company 100% | 5.0 | 0% | 20.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:bargain_hunter leads with mean net worth 448,292 and 1 wins in 10 seats, 2% above rule:sniper.
rule:conservative_investor is last (mean 18,208, mean rank 18.5); 4 bots had seats that ended with no store.
