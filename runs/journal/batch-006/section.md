## Batch 6 (games 101-120)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 18 | 164,628 | 163,952 | 2.2 | 7 | 18 |
| rule:monopoly_hunter | 16 | 142,378 | 147,000 | 3.1 | 4 | 16 |
| rule:queue_jumper | 9 | 141,174 | 132,587 | 4.1 | 1 | 9 |
| rule:secure_first | 12 | 137,715 | 133,136 | 4.6 | 2 | 12 |
| rule:champion | 11 | 136,186 | 128,327 | 5.5 | 0 | 11 |
| rule:dnq_guard | 11 | 131,688 | 124,039 | 5.5 | 2 | 11 |
| rule:cash_fortress | 11 | 127,584 | 124,469 | 6.1 | 1 | 11 |
| rule:value_aggr | 21 | 126,001 | 123,894 | 5.9 | 0 | 21 |
| rule:bargain_hunter | 13 | 123,741 | 124,799 | 7.6 | 0 | 12 |
| rule:adaptive_inc | 13 | 123,683 | 115,068 | 7.1 | 0 | 13 |
| rule:rival_reader | 6 | 121,884 | 117,871 | 7.7 | 0 | 6 |
| rule:adaptive_snipe | 9 | 121,165 | 117,486 | 7.4 | 0 | 9 |
| rule:margin_shield | 15 | 119,838 | 119,768 | 7.7 | 0 | 15 |
| rule:bigzone_fighter | 13 | 111,236 | 110,285 | 8.0 | 1 | 13 |
| rule:lean_jit | 14 | 109,360 | 106,773 | 9.2 | 0 | 14 |
| rule:value | 40 | 104,422 | 100,000 | 17.9 | 0 | 6 |
| rule:two_store | 16 | 83,155 | 58,872 | 9.4 | 2 | 16 |
| rule:multi_supplier | 25 | 61,655 | 55,582 | 10.9 | 0 | 25 |
| rule:supplier_hoarder | 11 | 22,145 | 27,755 | 13.2 | 0 | 11 |
| rule:high_bidder | 14 | 16,584 | 19,738 | 14.4 | 0 | 14 |
| rule:adaptive | 19 | 14,390 | 8,599 | 15.1 | 0 | 19 |
| rule:price_cutter | 20 | 11,965 | 14,100 | 15.2 | 0 | 20 |
| rule:strong | 14 | 10,818 | 11,219 | 15.4 | 0 | 14 |
| rule:sloppy | 19 | 10,720 | 14,488 | 16.0 | 0 | 19 |
| rule:conservative_investor | 13 | 6,097 | 4,246 | 16.6 | 0 | 13 |
| rule:dynamic_economist | 17 | 5,689 | 4,818 | 15.9 | 0 | 17 |

![net worth per bot](journal/batch-006/boxplot.png)

![net worth over ticks](journal/batch-006/networth.png)

### Map (seed 24004, datagen:value)

![store owners](journal/batch-006/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 2.0 | 348 | 4.8 | 29,728 | 0.47 | 30,113 | 2.06 | Mirage Caravan 39%, Lantern Carriers 31%, Sandfire Spice Company 30% | 75.4 | 94% | 4.9 |
| rule:monopoly_hunter | 1.9 | 358 | 4.6 | 28,678 | 0.41 | 29,541 | 2.30 | Mirage Caravan 40%, Sandfire Spice Company 35%, Lantern Carriers 25% | 69.2 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 358 | 1.7 | 27,612 | 0.67 | 29,328 | 2.10 | Sandfire Spice Company 84%, Mirage Caravan 15%, Lantern Carriers 1% | 50.2 | 94% | 4.9 |
| rule:secure_first | 1.3 | 360 | 33.2 | 17,836 | 0.09 | 30,927 | 2.06 | Sandfire Spice Company 37%, Mirage Caravan 34%, Lantern Carriers 27% | 50.2 | 94% | 4.9 |
| rule:champion | 1.1 | 379 | 2.9 | 28,614 | 0.39 | 32,164 | 2.05 | Mirage Caravan 37%, Sandfire Spice Company 34%, Lantern Carriers 29% | 39.5 | 94% | 4.9 |
| rule:dnq_guard | 1.2 | 349 | 3.7 | 29,343 | 0.37 | 28,728 | 2.07 | Mirage Caravan 40%, Sandfire Spice Company 34%, Lantern Carriers 24% | 46.9 | 93% | 4.9 |
| rule:cash_fortress | 1.0 | 384 | 1.3 | 27,419 | 0.79 | 26,666 | 2.05 | Mirage Caravan 40%, Sandfire Spice Company 35%, Lantern Carriers 24% | 39.3 | 94% | 4.9 |
| rule:value_aggr | 2.0 | 351 | 16.4 | 24,901 | 0.29 | 35,935 | 1.92 | Mirage Caravan 35%, Sandfire Spice Company 33%, Lantern Carriers 31% | 65.2 | 5% | 4.9 |
| rule:bargain_hunter | 0.9 | 368 | 2.4 | 26,661 | 0.44 | 25,243 | 2.05 | Mirage Caravan 42%, Sandfire Spice Company 37%, Lantern Carriers 21% | 35.5 | 94% | 4.9 |
| rule:adaptive_inc | 1.3 | 373 | 31.5 | 19,704 | 0.11 | 37,104 | 1.92 | Sandfire Spice Company 38%, Mirage Caravan 35%, Lantern Carriers 26% | 46.2 | 5% | 4.9 |
| rule:rival_reader | 1.2 | 357 | 2.2 | 24,009 | 0.70 | 25,666 | 1.79 | Mirage Caravan 36%, Sandfire Spice Company 33%, Lantern Carriers 31% | 45.2 | 94% | 4.9 |
| rule:adaptive_snipe | 1.1 | 355 | 3.1 | 28,989 | 0.48 | 29,966 | 1.92 | Sandfire Spice Company 40%, Mirage Caravan 38%, Lantern Carriers 22% | 37.3 | 6% | 4.9 |
| rule:margin_shield | 1.1 | 349 | 1.8 | 25,757 | 0.59 | 25,949 | 2.42 | Mirage Caravan 40%, Sandfire Spice Company 37%, Lantern Carriers 22% | 36.7 | 95% | 4.9 |
| rule:bigzone_fighter | 1.5 | 393 | 2.0 | 38,992 | 0.86 | 41,986 | 1.72 | Mirage Caravan 35%, Sandfire Spice Company 34%, Lantern Carriers 30% | 62.7 | 94% | 4.9 |
| rule:lean_jit | 1.2 | 359 | 1.7 | 28,314 | 0.71 | 30,628 | 2.09 | Lantern Carriers 40%, Mirage Caravan 28%, Sandfire Spice Company 17% | 116.6 | 2% | 3.0 |
| rule:value | 0.2 | 361 | 39.1 | 17,741 | 0.02 | 24,691 | 1.94 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 27% | 8.0 | 2% | 4.9 |
| rule:two_store | 1.1 | 362 | 2.3 | 49,875 | 0.49 | 72,299 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 25% | 45.4 | 94% | 4.8 |
| rule:multi_supplier | 1.0 | 375 | 12.6 | 50,314 | 0.21 | 54,681 | 2.01 | Sandfire Spice Company 33%, Mirage Caravan 33%, Lantern Carriers 33% | 36.0 | 0% | 5.0 |
| rule:supplier_hoarder | 1.6 | 357 | 20.8 | 38,066 | 0.23 | 39,541 | 2.06 | Sandfire Spice Company 71%, Mirage Caravan 29% | 16.5 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 345 | 14.4 | 52,256 | 0.15 | 60,401 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:adaptive | 1.0 | 336 | 11.3 | 45,345 | 0.21 | 49,306 | 2.01 | Sandfire Spice Company 100% | 8.7 | 0% | 5.0 |
| rule:price_cutter | 1.4 | 369 | 17.9 | 42,826 | 0.23 | 43,687 | 1.28 | Sandfire Spice Company 100% | 1.3 | 0% | 5.0 |
| rule:strong | 1.6 | 366 | 16.6 | 40,085 | 0.29 | 41,958 | 2.06 | Sandfire Spice Company 100% | 1.0 | 0% | 5.0 |
| rule:sloppy | 1.0 | 359 | 11.9 | 40,389 | 0.18 | 47,851 | 2.06 | Sandfire Spice Company 100% | 2.4 | 0% | 5.0 |
| rule:conservative_investor | 1.2 | 350 | 21.5 | 34,830 | 0.09 | 42,454 | 1.74 | Sandfire Spice Company 100% | 12.2 | 0% | 5.0 |
| rule:dynamic_economist | 1.4 | 342 | 21.6 | 40,934 | 0.10 | 46,784 | 1.74 | Sandfire Spice Company 100% | 10.2 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 164,628 and 7 wins in 18 seats, 16% above rule:monopoly_hunter.
rule:dynamic_economist is last (mean 5,689, mean rank 15.9); 2 bots had seats that ended with no store.
