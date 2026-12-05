## Batch 4 (games 61-80)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 17 | 150,070 | 148,157 | 2.5 | 5 | 17 |
| rule:secure_first | 10 | 142,879 | 141,171 | 4.0 | 3 | 10 |
| rule:champion | 10 | 132,882 | 129,046 | 5.4 | 0 | 10 |
| rule:cash_fortress | 20 | 131,249 | 128,693 | 5.2 | 2 | 20 |
| rule:queue_jumper | 40 | 128,615 | 122,872 | 6.0 | 5 | 40 |
| rule:dnq_guard | 12 | 124,040 | 124,112 | 7.4 | 0 | 12 |
| rule:monopoly_hunter | 22 | 122,782 | 135,364 | 5.9 | 2 | 22 |
| rule:value_aggr | 10 | 122,623 | 122,943 | 6.2 | 0 | 10 |
| rule:bargain_hunter | 10 | 121,742 | 129,133 | 10.7 | 0 | 6 |
| rule:rival_reader | 13 | 120,615 | 119,840 | 9.1 | 0 | 13 |
| rule:adaptive_snipe | 16 | 118,633 | 116,855 | 8.3 | 0 | 16 |
| rule:margin_shield | 19 | 118,622 | 116,804 | 8.2 | 0 | 19 |
| rule:value | 13 | 116,602 | 111,213 | 12.8 | 1 | 7 |
| rule:adaptive_inc | 13 | 114,436 | 113,754 | 10.5 | 0 | 13 |
| rule:bigzone_fighter | 14 | 109,426 | 104,065 | 9.8 | 1 | 14 |
| rule:lean_jit | 9 | 105,009 | 106,340 | 10.4 | 0 | 9 |
| rule:two_store | 15 | 75,766 | 53,375 | 10.9 | 1 | 15 |
| rule:multi_supplier | 15 | 58,531 | 57,306 | 12.7 | 0 | 15 |
| rule:supplier_hoarder | 9 | 23,601 | 19,893 | 14.7 | 0 | 9 |
| rule:adaptive | 13 | 22,881 | 8,788 | 15.8 | 0 | 13 |
| rule:high_bidder | 25 | 19,738 | 19,738 | 16.0 | 0 | 25 |
| rule:strong | 16 | 12,393 | 14,488 | 17.2 | 0 | 16 |
| rule:price_cutter | 19 | 12,127 | 14,488 | 17.3 | 0 | 19 |
| rule:sloppy | 16 | 11,611 | 14,269 | 17.0 | 0 | 16 |
| rule:conservative_investor | 11 | 5,905 | 4,970 | 18.8 | 0 | 11 |
| rule:dynamic_economist | 13 | 4,170 | 4,790 | 18.2 | 0 | 13 |

![net worth per bot](journal/batch-004/boxplot.png)

![net worth over ticks](journal/batch-004/networth.png)

### Map (seed 22011, datagen:queue_jumper)

![store owners](journal/batch-004/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.8 | 367 | 4.7 | 22,069 | 0.42 | 24,409 | 2.06 | Mirage Caravan 39%, Sandfire Spice Company 33%, Lantern Carriers 28% | 69.9 | 94% | 4.9 |
| rule:secure_first | 1.5 | 364 | 25.9 | 17,521 | 0.11 | 34,264 | 2.07 | Mirage Caravan 36%, Lantern Carriers 33%, Sandfire Spice Company 28% | 58.6 | 94% | 4.9 |
| rule:champion | 1.1 | 350 | 2.9 | 23,193 | 0.38 | 28,450 | 2.04 | Mirage Caravan 42%, Sandfire Spice Company 32%, Lantern Carriers 25% | 43.1 | 94% | 4.9 |
| rule:cash_fortress | 1.0 | 364 | 1.6 | 29,749 | 0.65 | 31,128 | 2.05 | Mirage Caravan 39%, Sandfire Spice Company 33%, Lantern Carriers 27% | 38.8 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 359 | 4.0 | 24,912 | 0.29 | 27,507 | 2.14 | Sandfire Spice Company 76%, Mirage Caravan 22%, Lantern Carriers 2% | 36.8 | 27% | 4.9 |
| rule:dnq_guard | 1.0 | 356 | 3.2 | 23,767 | 0.35 | 29,473 | 2.05 | Mirage Caravan 39%, Sandfire Spice Company 32%, Lantern Carriers 29% | 37.2 | 94% | 4.9 |
| rule:monopoly_hunter | 1.6 | 341 | 5.0 | 29,220 | 0.34 | 36,587 | 2.31 | Mirage Caravan 41%, Sandfire Spice Company 36%, Lantern Carriers 23% | 60.2 | 94% | 4.9 |
| rule:value_aggr | 2.0 | 362 | 10.2 | 29,033 | 0.49 | 34,032 | 1.91 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 31% | 67.8 | 6% | 4.9 |
| rule:bargain_hunter | 0.6 | 355 | 1.8 | 22,416 | 0.35 | 35,510 | 2.06 | Mirage Caravan 43%, Sandfire Spice Company 33%, Lantern Carriers 25% | 24.4 | 95% | 5.0 |
| rule:rival_reader | 1.0 | 356 | 2.4 | 26,287 | 0.45 | 31,055 | 1.83 | Mirage Caravan 41%, Sandfire Spice Company 31%, Lantern Carriers 28% | 40.1 | 96% | 4.9 |
| rule:adaptive_snipe | 1.0 | 349 | 3.0 | 23,807 | 0.37 | 29,696 | 1.91 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 28% | 31.6 | 4% | 4.9 |
| rule:margin_shield | 1.0 | 383 | 2.8 | 24,203 | 0.35 | 27,868 | 2.42 | Mirage Caravan 44%, Sandfire Spice Company 34%, Lantern Carriers 21% | 31.9 | 94% | 4.9 |
| rule:value | 0.7 | 372 | 39.2 | 16,160 | 0.05 | 27,153 | 1.92 | Mirage Caravan 39%, Sandfire Spice Company 38%, Lantern Carriers 23% | 22.2 | 9% | 4.9 |
| rule:adaptive_inc | 1.1 | 353 | 40.2 | 16,250 | 0.07 | 37,680 | 1.92 | Sandfire Spice Company 36%, Mirage Caravan 33%, Lantern Carriers 29% | 36.1 | 5% | 5.0 |
| rule:bigzone_fighter | 1.6 | 412 | 2.2 | 42,859 | 0.81 | 46,520 | 1.73 | Mirage Caravan 39%, Lantern Carriers 31%, Sandfire Spice Company 29% | 65.7 | 95% | 4.9 |
| rule:lean_jit | 1.0 | 360 | 2.8 | 22,001 | 0.38 | 29,910 | 2.10 | Lantern Carriers 39%, Mirage Caravan 28%, Sandfire Spice Company 17% | 91.0 | 2% | 3.0 |
| rule:two_store | 1.1 | 331 | 3.3 | 44,860 | 0.33 | 80,662 | 2.07 | Mirage Caravan 41%, Sandfire Spice Company 29%, Lantern Carriers 29% | 43.7 | 94% | 4.9 |
| rule:multi_supplier | 1.1 | 373 | 15.2 | 46,655 | 0.20 | 47,466 | 2.01 | Mirage Caravan 33%, Sandfire Spice Company 33%, Lantern Carriers 33% | 38.4 | 0% | 5.0 |
| rule:supplier_hoarder | 1.4 | 354 | 21.7 | 43,074 | 0.21 | 41,887 | 2.06 | Sandfire Spice Company 77%, Mirage Caravan 23% | 17.3 | 0% | 5.0 |
| rule:adaptive | 1.0 | 362 | 12.3 | 48,082 | 0.21 | 53,088 | 2.01 | Sandfire Spice Company 100% | 8.8 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 360 | 11.5 | 50,803 | 0.20 | 60,012 | 2.06 | Sandfire Spice Company 100% | 1.0 | 0% | 5.0 |
| rule:strong | 1.6 | 348 | 16.1 | 38,786 | 0.28 | 42,334 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:price_cutter | 1.5 | 354 | 18.7 | 38,999 | 0.24 | 40,696 | 1.28 | Sandfire Spice Company 96%, Mirage Caravan 4% | 1.3 | 0% | 5.0 |
| rule:sloppy | 1.0 | 353 | 12.5 | 44,560 | 0.19 | 47,799 | 2.06 | Sandfire Spice Company 100% | 2.6 | 0% | 5.0 |
| rule:conservative_investor | 1.4 | 365 | 20.0 | 38,154 | 0.11 | 41,482 | 1.75 | Sandfire Spice Company 100% | 13.3 | 0% | 5.0 |
| rule:dynamic_economist | 1.4 | 341 | 26.2 | 39,333 | 0.08 | 47,233 | 1.74 | Sandfire Spice Company 100% | 10.8 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 150,070 and 5 wins in 17 seats, 5% above rule:secure_first.
rule:dynamic_economist is last (mean 4,170, mean rank 18.2); 2 bots had seats that ended with no store.
