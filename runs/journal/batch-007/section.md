## Batch 7 (games 121-140)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 17 | 134,326 | 135,555 | 5.5 | 7 | 15 |
| rule:monopoly_hunter | 14 | 130,116 | 142,138 | 4.0 | 5 | 14 |
| rule:dnq_guard | 12 | 129,259 | 127,504 | 5.3 | 0 | 12 |
| rule:secure_first | 14 | 128,775 | 126,485 | 4.4 | 1 | 14 |
| rule:queue_jumper | 18 | 127,593 | 127,158 | 5.3 | 3 | 18 |
| rule:cash_fortress | 18 | 122,834 | 122,809 | 5.9 | 1 | 18 |
| rule:champion | 12 | 121,806 | 120,956 | 5.6 | 2 | 12 |
| rule:bargain_hunter | 15 | 121,121 | 120,522 | 8.9 | 1 | 11 |
| rule:margin_shield | 16 | 119,115 | 115,652 | 8.1 | 0 | 16 |
| rule:rival_reader | 15 | 118,360 | 117,404 | 8.3 | 0 | 15 |
| rule:adaptive_snipe | 13 | 117,988 | 117,509 | 8.0 | 0 | 13 |
| rule:value_aggr | 14 | 117,808 | 116,756 | 6.6 | 0 | 14 |
| rule:adaptive_inc | 7 | 109,042 | 111,439 | 9.4 | 0 | 7 |
| rule:lean_jit | 12 | 108,029 | 104,787 | 10.0 | 0 | 12 |
| rule:value | 15 | 107,594 | 100,000 | 16.0 | 0 | 4 |
| rule:bigzone_fighter | 40 | 103,604 | 103,208 | 9.7 | 0 | 40 |
| rule:two_store | 15 | 73,560 | 59,084 | 12.4 | 0 | 14 |
| rule:multi_supplier | 18 | 46,806 | 45,609 | 12.6 | 0 | 18 |
| rule:supplier_hoarder | 13 | 23,054 | 27,464 | 14.4 | 0 | 13 |
| rule:high_bidder | 14 | 19,063 | 19,738 | 14.9 | 0 | 14 |
| rule:strong | 17 | 15,736 | 16,385 | 16.7 | 0 | 17 |
| rule:adaptive | 12 | 15,208 | 8,388 | 16.8 | 0 | 12 |
| rule:price_cutter | 16 | 11,945 | 13,162 | 16.4 | 0 | 16 |
| rule:sloppy | 18 | 11,415 | 14,353 | 16.1 | 0 | 18 |
| rule:conservative_investor | 14 | 7,444 | 6,002 | 17.4 | 0 | 14 |
| rule:dynamic_economist | 11 | 4,236 | 3,210 | 17.4 | 0 | 11 |

![net worth per bot](journal/batch-007/boxplot.png)

![net worth over ticks](journal/batch-007/networth.png)

### Map (seed 25014, datagen:bigzone_fighter)

![store owners](journal/batch-007/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.4 | 351 | 4.4 | 26,606 | 0.33 | 27,653 | 2.05 | Mirage Caravan 36%, Lantern Carriers 31%, Sandfire Spice Company 30% | 50.7 | 94% | 4.9 |
| rule:monopoly_hunter | 1.8 | 345 | 4.4 | 31,510 | 0.42 | 31,660 | 2.31 | Mirage Caravan 37%, Sandfire Spice Company 36%, Lantern Carriers 25% | 68.0 | 94% | 4.9 |
| rule:dnq_guard | 1.0 | 375 | 2.8 | 30,536 | 0.44 | 32,797 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 32%, Lantern Carriers 29% | 37.1 | 95% | 4.9 |
| rule:secure_first | 1.1 | 336 | 45.2 | 14,529 | 0.07 | 33,021 | 2.07 | Mirage Caravan 37%, Sandfire Spice Company 33%, Lantern Carriers 29% | 41.8 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 361 | 2.7 | 22,621 | 0.40 | 30,188 | 2.12 | Sandfire Spice Company 77%, Mirage Caravan 22%, Lantern Carriers 1% | 47.8 | 95% | 4.9 |
| rule:cash_fortress | 1.0 | 345 | 2.1 | 26,579 | 0.49 | 27,633 | 2.08 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 26% | 39.1 | 95% | 4.9 |
| rule:champion | 1.2 | 327 | 2.9 | 24,261 | 0.44 | 26,677 | 2.09 | Mirage Caravan 36%, Sandfire Spice Company 34%, Lantern Carriers 27% | 41.8 | 95% | 4.9 |
| rule:bargain_hunter | 0.7 | 366 | 2.1 | 25,048 | 0.39 | 31,125 | 2.08 | Sandfire Spice Company 37%, Mirage Caravan 32%, Lantern Carriers 29% | 28.2 | 95% | 4.9 |
| rule:margin_shield | 1.1 | 351 | 2.6 | 23,269 | 0.41 | 26,511 | 2.43 | Mirage Caravan 39%, Sandfire Spice Company 36%, Lantern Carriers 24% | 35.4 | 94% | 4.9 |
| rule:rival_reader | 1.0 | 372 | 2.7 | 26,756 | 0.43 | 32,144 | 1.84 | Mirage Caravan 37%, Sandfire Spice Company 32%, Lantern Carriers 29% | 37.9 | 94% | 4.9 |
| rule:adaptive_snipe | 1.0 | 364 | 4.0 | 23,116 | 0.28 | 27,867 | 1.92 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 27% | 33.0 | 9% | 4.9 |
| rule:value_aggr | 2.0 | 326 | 13.6 | 26,544 | 0.35 | 33,967 | 1.91 | Sandfire Spice Company 37%, Mirage Caravan 33%, Lantern Carriers 28% | 61.4 | 9% | 4.9 |
| rule:adaptive_inc | 1.0 | 371 | 54.7 | 13,058 | 0.06 | 38,974 | 1.91 | Sandfire Spice Company 40%, Mirage Caravan 33%, Lantern Carriers 25% | 32.6 | 12% | 5.0 |
| rule:lean_jit | 1.0 | 357 | 2.5 | 22,294 | 0.41 | 22,371 | 2.10 | Lantern Carriers 34%, Mirage Caravan 25%, Sandfire Spice Company 19% | 93.8 | 3% | 3.0 |
| rule:value | 0.3 | 354 | 38.4 | 15,720 | 0.02 | 25,227 | 1.93 | Sandfire Spice Company 39%, Lantern Carriers 30%, Mirage Caravan 28% | 10.6 | 8% | 4.9 |
| rule:bigzone_fighter | 1.6 | 396 | 3.0 | 36,231 | 0.68 | 42,793 | 1.80 | Mirage Caravan 33%, Lantern Carriers 33%, Sandfire Spice Company 31% | 55.8 | 23% | 4.9 |
| rule:two_store | 0.9 | 362 | 3.4 | 37,997 | 0.29 | 75,635 | 2.08 | Sandfire Spice Company 38%, Mirage Caravan 35%, Lantern Carriers 26% | 36.5 | 95% | 4.9 |
| rule:multi_supplier | 1.1 | 353 | 15.9 | 45,805 | 0.18 | 46,854 | 2.01 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 33% | 37.9 | 0% | 5.0 |
| rule:supplier_hoarder | 1.6 | 334 | 16.5 | 37,316 | 0.28 | 42,511 | 2.06 | Sandfire Spice Company 68%, Mirage Caravan 32% | 16.8 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 340 | 18.9 | 55,799 | 0.15 | 60,012 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:strong | 1.5 | 357 | 17.8 | 36,750 | 0.26 | 42,873 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:adaptive | 1.0 | 373 | 10.2 | 47,016 | 0.25 | 53,627 | 2.01 | Sandfire Spice Company 100% | 8.3 | 0% | 5.0 |
| rule:price_cutter | 1.7 | 361 | 22.4 | 41,249 | 0.24 | 38,681 | 1.28 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:sloppy | 1.0 | 372 | 12.2 | 42,913 | 0.20 | 47,232 | 2.06 | Sandfire Spice Company 100% | 2.4 | 0% | 5.0 |
| rule:conservative_investor | 1.1 | 354 | 21.7 | 31,152 | 0.08 | 45,789 | 1.74 | Sandfire Spice Company 100% | 12.9 | 0% | 5.0 |
| rule:dynamic_economist | 1.3 | 367 | 17.4 | 39,460 | 0.11 | 49,560 | 1.74 | Sandfire Spice Company 100% | 11.5 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 134,326 and 7 wins in 17 seats, 3% above rule:monopoly_hunter.
rule:dynamic_economist is last (mean 4,236, mean rank 17.4); 4 bots had seats that ended with no store.
