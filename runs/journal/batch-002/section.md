## Batch 2 (games 21-40)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 23 | 151,095 | 150,689 | 1.9 | 11 | 23 |
| rule:monopoly_hunter | 12 | 133,845 | 133,776 | 4.8 | 1 | 12 |
| rule:champion | 13 | 133,078 | 125,833 | 4.9 | 1 | 13 |
| rule:secure_first | 15 | 132,803 | 134,398 | 4.9 | 2 | 15 |
| rule:queue_jumper | 18 | 129,843 | 128,070 | 4.5 | 1 | 18 |
| rule:cash_fortress | 15 | 124,796 | 124,447 | 5.5 | 0 | 15 |
| rule:dnq_guard | 17 | 120,324 | 117,084 | 6.9 | 0 | 17 |
| rule:value_aggr | 16 | 117,884 | 116,848 | 8.1 | 0 | 16 |
| rule:margin_shield | 10 | 116,693 | 115,591 | 8.2 | 0 | 10 |
| rule:adaptive_snipe | 17 | 115,818 | 114,589 | 8.2 | 0 | 17 |
| rule:rival_reader | 17 | 115,330 | 114,538 | 8.1 | 0 | 17 |
| rule:adaptive_inc | 18 | 113,512 | 113,025 | 9.2 | 1 | 18 |
| rule:value | 13 | 111,837 | 116,263 | 13.2 | 0 | 7 |
| rule:lean_jit | 17 | 104,614 | 104,505 | 11.8 | 0 | 17 |
| rule:bargain_hunter | 10 | 103,409 | 100,000 | 17.9 | 0 | 2 |
| rule:bigzone_fighter | 13 | 102,677 | 103,726 | 9.4 | 1 | 13 |
| rule:two_store | 40 | 83,360 | 81,272 | 11.0 | 2 | 40 |
| rule:multi_supplier | 11 | 46,053 | 47,130 | 13.4 | 0 | 11 |
| rule:supplier_hoarder | 15 | 26,125 | 29,003 | 15.4 | 0 | 15 |
| rule:high_bidder | 13 | 17,524 | 19,738 | 16.1 | 0 | 13 |
| rule:strong | 17 | 15,223 | 16,047 | 16.6 | 0 | 17 |
| rule:sloppy | 8 | 12,414 | 14,488 | 17.0 | 0 | 8 |
| rule:price_cutter | 6 | 11,125 | 13,630 | 16.3 | 0 | 6 |
| rule:adaptive | 17 | 9,014 | 5,800 | 17.5 | 0 | 17 |
| rule:dynamic_economist | 14 | 7,107 | 6,570 | 17.8 | 0 | 14 |
| rule:conservative_investor | 15 | 4,694 | 4,073 | 17.9 | 0 | 15 |

![net worth per bot](journal/batch-002/boxplot.png)

![net worth over ticks](journal/batch-002/networth.png)

### Map (seed 20014, datagen:two_store)

![store owners](journal/batch-002/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.9 | 352 | 4.3 | 25,350 | 0.49 | 26,015 | 2.06 | Mirage Caravan 36%, Sandfire Spice Company 31%, Lantern Carriers 30% | 73.9 | 94% | 4.9 |
| rule:monopoly_hunter | 1.6 | 350 | 3.9 | 27,383 | 0.40 | 26,492 | 2.32 | Mirage Caravan 41%, Sandfire Spice Company 34%, Lantern Carriers 24% | 56.3 | 93% | 4.9 |
| rule:champion | 1.1 | 358 | 2.1 | 24,935 | 0.52 | 31,397 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 24% | 41.2 | 94% | 4.9 |
| rule:secure_first | 1.3 | 355 | 29.3 | 16,548 | 0.09 | 34,095 | 2.07 | Mirage Caravan 37%, Lantern Carriers 31%, Sandfire Spice Company 30% | 46.3 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 377 | 2.7 | 27,854 | 0.39 | 28,107 | 2.12 | Sandfire Spice Company 75%, Mirage Caravan 24%, Lantern Carriers 1% | 44.8 | 94% | 4.9 |
| rule:cash_fortress | 1.0 | 352 | 1.9 | 26,472 | 0.54 | 28,331 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 25% | 38.1 | 94% | 4.9 |
| rule:dnq_guard | 1.0 | 374 | 2.6 | 22,514 | 0.40 | 28,051 | 2.08 | Mirage Caravan 37%, Sandfire Spice Company 33%, Lantern Carriers 29% | 37.2 | 93% | 4.9 |
| rule:value_aggr | 2.0 | 362 | 15.2 | 23,619 | 0.34 | 36,923 | 1.91 | Mirage Caravan 37%, Lantern Carriers 32%, Sandfire Spice Company 30% | 63.6 | 10% | 4.9 |
| rule:margin_shield | 1.0 | 359 | 2.6 | 27,192 | 0.38 | 25,828 | 2.42 | Mirage Caravan 40%, Sandfire Spice Company 38%, Lantern Carriers 21% | 33.4 | 94% | 4.9 |
| rule:adaptive_snipe | 1.0 | 370 | 3.2 | 23,603 | 0.36 | 30,540 | 1.92 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 28% | 29.5 | 8% | 4.9 |
| rule:rival_reader | 1.1 | 356 | 2.2 | 23,915 | 0.53 | 29,717 | 1.83 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 31% | 39.4 | 95% | 4.9 |
| rule:adaptive_inc | 1.2 | 369 | 37.2 | 14,984 | 0.09 | 37,608 | 1.91 | Mirage Caravan 38%, Sandfire Spice Company 31%, Lantern Carriers 29% | 36.3 | 11% | 4.9 |
| rule:value | 0.6 | 366 | 32.9 | 15,673 | 0.04 | 22,700 | 1.92 | Mirage Caravan 39%, Sandfire Spice Company 38%, Lantern Carriers 23% | 19.3 | 8% | 5.0 |
| rule:lean_jit | 1.0 | 353 | 2.4 | 25,422 | 0.41 | 29,085 | 2.09 | Lantern Carriers 35%, Mirage Caravan 27%, Sandfire Spice Company 19% | 92.7 | 4% | 3.0 |
| rule:bargain_hunter | 0.2 | 370 | 1.7 | 26,941 | 0.12 | 25,008 | 2.07 | Sandfire Spice Company 42%, Mirage Caravan 35%, Lantern Carriers 23% | 6.7 | 93% | 4.8 |
| rule:bigzone_fighter | 1.5 | 392 | 2.4 | 39,994 | 0.80 | 46,303 | 1.78 | Lantern Carriers 35%, Sandfire Spice Company 31%, Mirage Caravan 30% | 65.4 | 93% | 4.9 |
| rule:two_store | 1.1 | 350 | 4.4 | 40,746 | 0.29 | 64,388 | 2.10 | Sandfire Spice Company 35%, Mirage Caravan 34%, Lantern Carriers 29% | 35.9 | 27% | 4.9 |
| rule:multi_supplier | 1.0 | 356 | 12.2 | 49,689 | 0.23 | 50,962 | 2.01 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 33% | 36.0 | 0% | 5.0 |
| rule:supplier_hoarder | 1.5 | 353 | 17.1 | 41,895 | 0.27 | 43,941 | 2.06 | Sandfire Spice Company 76%, Mirage Caravan 24% | 16.1 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 345 | 16.2 | 52,342 | 0.15 | 60,010 | 2.06 | Sandfire Spice Company 100% | 1.2 | 0% | 5.0 |
| rule:strong | 1.5 | 366 | 18.3 | 37,352 | 0.23 | 39,829 | 2.06 | Sandfire Spice Company 100% | 1.3 | 0% | 5.0 |
| rule:sloppy | 1.0 | 375 | 13.5 | 41,442 | 0.18 | 45,010 | 2.06 | Sandfire Spice Company 100% | 2.5 | 0% | 5.0 |
| rule:price_cutter | 1.8 | 348 | 19.0 | 38,682 | 0.35 | 41,113 | 1.28 | Sandfire Spice Company 100% | 0.7 | 0% | 5.0 |
| rule:adaptive | 1.0 | 329 | 11.8 | 44,682 | 0.23 | 48,107 | 2.01 | Sandfire Spice Company 100% | 7.3 | 0% | 5.0 |
| rule:dynamic_economist | 1.1 | 349 | 20.4 | 38,356 | 0.09 | 52,632 | 1.74 | Sandfire Spice Company 100% | 9.3 | 0% | 5.0 |
| rule:conservative_investor | 1.4 | 354 | 14.6 | 34,786 | 0.14 | 39,252 | 1.74 | Sandfire Spice Company 100% | 12.9 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 151,095 and 11 wins in 23 seats, 13% above rule:monopoly_hunter.
rule:conservative_investor is last (mean 4,694, mean rank 17.9); 2 bots had seats that ended with no store.
