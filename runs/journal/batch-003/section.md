## Batch 3 (games 41-60)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 10 | 150,899 | 153,196 | 1.9 | 5 | 10 |
| rule:secure_first | 18 | 142,028 | 133,448 | 4.1 | 5 | 18 |
| rule:monopoly_hunter | 13 | 141,115 | 145,163 | 2.8 | 5 | 13 |
| rule:queue_jumper | 11 | 130,875 | 126,313 | 5.5 | 0 | 11 |
| rule:cash_fortress | 21 | 125,817 | 125,807 | 6.9 | 0 | 21 |
| rule:champion | 17 | 122,475 | 121,313 | 6.9 | 0 | 17 |
| rule:value_aggr | 22 | 122,357 | 118,759 | 6.4 | 1 | 22 |
| rule:dnq_guard | 11 | 121,886 | 121,887 | 7.5 | 1 | 11 |
| rule:margin_shield | 13 | 119,818 | 119,401 | 8.1 | 0 | 13 |
| rule:adaptive_snipe | 8 | 119,025 | 117,960 | 8.0 | 0 | 8 |
| rule:rival_reader | 19 | 117,304 | 113,131 | 9.1 | 0 | 19 |
| rule:adaptive_inc | 11 | 117,068 | 111,539 | 9.4 | 0 | 11 |
| rule:two_store | 18 | 116,772 | 125,993 | 6.2 | 2 | 18 |
| rule:bargain_hunter | 40 | 116,476 | 117,311 | 10.1 | 0 | 34 |
| rule:value | 14 | 112,251 | 110,089 | 12.6 | 1 | 7 |
| rule:bigzone_fighter | 8 | 107,647 | 106,132 | 9.0 | 0 | 8 |
| rule:lean_jit | 11 | 103,933 | 102,844 | 13.1 | 0 | 11 |
| rule:multi_supplier | 17 | 53,046 | 49,076 | 13.6 | 0 | 17 |
| rule:supplier_hoarder | 17 | 20,070 | 23,163 | 15.9 | 0 | 17 |
| rule:high_bidder | 11 | 19,738 | 19,738 | 17.3 | 0 | 11 |
| rule:adaptive | 12 | 18,590 | 19,048 | 15.1 | 0 | 12 |
| rule:strong | 13 | 12,796 | 14,272 | 16.8 | 0 | 13 |
| rule:sloppy | 14 | 10,426 | 11,029 | 16.7 | 0 | 14 |
| rule:price_cutter | 17 | 9,365 | 9,838 | 17.2 | 0 | 17 |
| rule:conservative_investor | 19 | 5,652 | 4,682 | 16.4 | 0 | 19 |
| rule:dynamic_economist | 15 | 5,473 | 5,690 | 17.5 | 0 | 15 |

![net worth per bot](journal/batch-003/boxplot.png)

![net worth over ticks](journal/batch-003/networth.png)

### Map (seed 21016, datagen:bargain_hunter)

![store owners](journal/batch-003/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.7 | 357 | 4.5 | 27,055 | 0.42 | 28,124 | 2.04 | Mirage Caravan 41%, Lantern Carriers 29%, Sandfire Spice Company 27% | 64.8 | 95% | 4.9 |
| rule:secure_first | 1.4 | 379 | 24.6 | 18,726 | 0.11 | 34,369 | 2.06 | Mirage Caravan 40%, Sandfire Spice Company 31%, Lantern Carriers 27% | 54.2 | 94% | 4.9 |
| rule:monopoly_hunter | 1.8 | 380 | 3.5 | 30,130 | 0.56 | 33,167 | 2.32 | Mirage Caravan 40%, Sandfire Spice Company 31%, Lantern Carriers 28% | 67.0 | 94% | 4.9 |
| rule:queue_jumper | 1.0 | 352 | 2.2 | 24,768 | 0.50 | 26,185 | 2.11 | Sandfire Spice Company 85%, Mirage Caravan 14%, Lantern Carriers 1% | 43.2 | 95% | 4.9 |
| rule:cash_fortress | 1.0 | 367 | 1.4 | 26,968 | 0.70 | 27,141 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 24% | 38.3 | 94% | 4.9 |
| rule:champion | 1.0 | 349 | 2.6 | 23,221 | 0.40 | 24,691 | 2.08 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 25% | 38.4 | 94% | 4.9 |
| rule:value_aggr | 2.0 | 356 | 10.8 | 29,998 | 0.40 | 35,114 | 1.91 | Mirage Caravan 34%, Lantern Carriers 33%, Sandfire Spice Company 30% | 66.2 | 8% | 4.9 |
| rule:dnq_guard | 1.0 | 357 | 3.6 | 26,010 | 0.32 | 29,254 | 2.07 | Mirage Caravan 37%, Sandfire Spice Company 36%, Lantern Carriers 26% | 40.0 | 95% | 4.9 |
| rule:margin_shield | 1.0 | 352 | 1.9 | 28,209 | 0.52 | 28,260 | 2.42 | Mirage Caravan 37%, Sandfire Spice Company 36%, Lantern Carriers 26% | 33.6 | 94% | 4.9 |
| rule:adaptive_snipe | 1.0 | 385 | 2.5 | 31,241 | 0.44 | 34,955 | 1.92 | Sandfire Spice Company 42%, Mirage Caravan 31%, Lantern Carriers 28% | 33.4 | 8% | 4.9 |
| rule:rival_reader | 1.0 | 361 | 2.2 | 24,411 | 0.49 | 31,535 | 1.85 | Mirage Caravan 37%, Lantern Carriers 30%, Sandfire Spice Company 29% | 40.6 | 95% | 4.9 |
| rule:adaptive_inc | 1.3 | 333 | 21.1 | 21,765 | 0.11 | 33,858 | 1.92 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 26% | 46.9 | 7% | 4.9 |
| rule:two_store | 1.2 | 351 | 2.8 | 31,714 | 0.44 | 40,971 | 2.07 | Sandfire Spice Company 35%, Mirage Caravan 35%, Lantern Carriers 28% | 49.1 | 94% | 4.9 |
| rule:bargain_hunter | 0.8 | 326 | 2.8 | 21,414 | 0.35 | 26,640 | 2.09 | Mirage Caravan 38%, Sandfire Spice Company 36%, Lantern Carriers 25% | 28.1 | 26% | 4.9 |
| rule:value | 0.7 | 369 | 30.2 | 14,116 | 0.06 | 25,536 | 1.91 | Sandfire Spice Company 36%, Mirage Caravan 32%, Lantern Carriers 28% | 23.9 | 10% | 4.9 |
| rule:bigzone_fighter | 1.6 | 406 | 2.8 | 38,531 | 0.68 | 43,300 | 1.73 | Mirage Caravan 36%, Lantern Carriers 30%, Sandfire Spice Company 27% | 67.6 | 95% | 4.9 |
| rule:lean_jit | 1.1 | 384 | 1.8 | 24,815 | 0.60 | 27,957 | 2.09 | Lantern Carriers 35%, Mirage Caravan 25%, Sandfire Spice Company 17% | 99.5 | 4% | 3.0 |
| rule:multi_supplier | 1.0 | 359 | 14.7 | 46,332 | 0.19 | 46,545 | 2.01 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 33% | 36.0 | 0% | 5.0 |
| rule:supplier_hoarder | 1.4 | 370 | 17.6 | 42,289 | 0.23 | 44,283 | 2.06 | Sandfire Spice Company 78%, Mirage Caravan 22% | 13.0 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 341 | 14.3 | 53,294 | 0.17 | 60,012 | 2.06 | Sandfire Spice Company 100% | 1.0 | 0% | 5.0 |
| rule:adaptive | 1.0 | 360 | 14.4 | 46,779 | 0.18 | 47,780 | 2.01 | Sandfire Spice Company 100% | 10.2 | 0% | 5.0 |
| rule:strong | 1.4 | 353 | 18.2 | 38,563 | 0.22 | 42,730 | 2.06 | Sandfire Spice Company 100% | 1.4 | 0% | 5.0 |
| rule:sloppy | 1.0 | 346 | 11.0 | 41,920 | 0.20 | 48,200 | 2.06 | Sandfire Spice Company 100% | 2.7 | 0% | 5.0 |
| rule:price_cutter | 1.5 | 356 | 17.0 | 38,298 | 0.24 | 42,534 | 1.28 | Sandfire Spice Company 100% | 1.4 | 0% | 5.0 |
| rule:conservative_investor | 1.3 | 363 | 18.4 | 34,090 | 0.11 | 41,716 | 1.74 | Sandfire Spice Company 100% | 13.3 | 0% | 5.0 |
| rule:dynamic_economist | 1.3 | 333 | 21.3 | 38,737 | 0.10 | 46,756 | 1.74 | Sandfire Spice Company 100% | 9.5 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 150,899 and 5 wins in 10 seats, 6% above rule:secure_first.
rule:dynamic_economist is last (mean 5,473, mean rank 17.5); 2 bots had seats that ended with no store.
