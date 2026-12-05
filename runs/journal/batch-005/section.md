## Batch 5 (games 81-100)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:two_store | 110 | 380,976 | 321,574 | 5.3 | 16 | 110 |
| rule:multi_supplier | 18 | 380,595 | 333,894 | 2.3 | 4 | 18 |
| expert:r5_work/bc/two_store/bc.pt | 110 | 116,237 | 111,441 | 10.1 | 0 | 110 |
| rule:dynamic_economist | 18 | 109,439 | 59,548 | 12.8 | 0 | 18 |
| rule:supplier_hoarder | 18 | 98,198 | 81,914 | 13.2 | 0 | 18 |
| rule:conservative_investor | 18 | 76,370 | 36,138 | 14.4 | 0 | 18 |
| rule:fast_adaptive | 18 | 74,294 | 38,878 | 15.2 | 0 | 18 |
| rule:zone_portfolio | 18 | 74,219 | 46,800 | 14.9 | 0 | 18 |
| rule:adaptive | 18 | 69,342 | 37,984 | 15.4 | 0 | 18 |
| rule:price_cutter | 18 | 62,460 | 228 | 15.7 | 0 | 18 |
| rule:strong | 18 | 47,010 | 29,274 | 16.1 | 0 | 18 |
| rule:high_bidder | 18 | 2,170 | 115 | 19.7 | 0 | 18 |

![net worth per bot](journal/batch-005/boxplot.png)

![net worth over ticks](journal/batch-005/networth.png)

### Map (seed 40009, mixed)

![store owners](journal/batch-005/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:two_store | 1.1 | 362 | 1.1 | 70,435 | 0.98 | 71,933 | 1.98 | Mirage Caravan 44%, Lantern Carriers 36%, Sandfire Spice Company 18% | 48.5 | 45% | 18.8 |
| rule:multi_supplier | 1.2 | 379 | 17.4 | 46,936 | 0.11 | 44,630 | 2.06 | Sandfire Spice Company 37%, Mirage Caravan 33%, Lantern Carriers 30% | 38.5 | 0% | 20.0 |
| expert:r5_work/bc/two_store/bc.pt | 1.2 | 359 | 11.1 | 57,956 | 0.19 | 80,239 | 2.01 | Amber Supply Cooperative 47%, Mirage Caravan 28%, Sandfire Spice Company 13% | 49.2 | 26% | 11.5 |
| rule:dynamic_economist | 1.4 | 369 | 31.7 | 45,365 | 0.08 | 45,689 | 1.79 | Sandfire Spice Company 100% | 15.2 | 0% | 20.0 |
| rule:supplier_hoarder | 1.8 | 352 | 16.2 | 41,620 | 0.24 | 39,037 | 2.06 | Sandfire Spice Company 57%, Mirage Caravan 43% | 20.2 | 0% | 20.0 |
| rule:conservative_investor | 1.1 | 346 | 20.9 | 43,394 | 0.08 | 48,889 | 1.80 | Sandfire Spice Company 100% | 11.6 | 0% | 20.0 |
| rule:fast_adaptive | 1.6 | 347 | 43.4 | 58,126 | 0.10 | 48,639 | 1.79 | Sandfire Spice Company 100% | 16.6 | 0% | 20.0 |
| rule:zone_portfolio | 1.1 | 339 | 37.2 | 62,768 | 0.08 | 57,411 | 1.79 | Sandfire Spice Company 100% | 12.0 | 0% | 20.0 |
| rule:adaptive | 1.1 | 357 | 13.1 | 46,621 | 0.14 | 52,992 | 2.06 | Sandfire Spice Company 93%, Mirage Caravan 7% | 11.1 | 0% | 20.0 |
| rule:price_cutter | 1.2 | 338 | 18.2 | 43,224 | 0.11 | 44,521 | 1.33 | Sandfire Spice Company 74%, Mirage Caravan 26% | 6.2 | 0% | 20.0 |
| rule:strong | 1.3 | 367 | 20.4 | 43,149 | 0.11 | 42,163 | 2.06 | Sandfire Spice Company 72%, Mirage Caravan 28% | 10.1 | 0% | 20.0 |
| rule:high_bidder | 1.1 | 369 | 19.1 | 49,077 | 0.10 | 56,606 | 2.06 | Sandfire Spice Company 100% | 1.6 | 0% | 20.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:two_store leads with mean net worth 380,976 and 16 wins in 110 seats, 0% above rule:multi_supplier.
rule:high_bidder is last (mean 2,170, mean rank 19.7); 0 bots had seats that ended with no store.
