## Batch 1 (games 1-20)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:champion | 60 | 132,050 | 126,658 | 2.7 | 20 | 60 |
| rule:multi_supplier | 76 | 66,427 | 65,634 | 5.0 | 0 | 76 |
| rule:supplier_hoarder | 16 | 20,012 | 20,450 | 7.9 | 0 | 16 |
| rule:adaptive | 76 | 7,074 | 1,866 | 13.3 | 0 | 76 |
| rule:strong | 76 | 6,135 | 2,769 | 14.7 | 0 | 76 |
| rule:conservative_investor | 16 | 3,954 | 2,060 | 13.9 | 0 | 16 |
| rule:dynamic_economist | 16 | 3,518 | 2,819 | 13.9 | 0 | 16 |
| rule:price_cutter | 16 | 2,157 | 84 | 16.8 | 0 | 16 |
| rule:zone_portfolio | 16 | 1,806 | 1,152 | 13.5 | 0 | 16 |
| rule:fast_adaptive | 16 | 1,306 | 846 | 14.8 | 0 | 16 |
| rule:high_bidder | 16 | 667 | 43 | 17.9 | 0 | 16 |

![net worth per bot](journal/batch-001/boxplot.png)

![net worth over ticks](journal/batch-001/networth.png)

### Map (seed 11, mixed)

![store owners](journal/batch-001/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:champion | 1.4 | 366 | 1.6 | 19,183 | 0.87 | 20,467 | 2.10 | Sandfire Spice Company 48%, Mirage Caravan 47%, Lantern Carriers 5% | 42.4 | 17% | 4.0 |
| rule:multi_supplier | 1.0 | 360 | 9.1 | 47,154 | 0.17 | 55,151 | 2.06 | Sandfire Spice Company 37%, Mirage Caravan 33%, Lantern Carriers 30% | 36.4 | 0% | 4.0 |
| rule:supplier_hoarder | 1.8 | 339 | 15.4 | 40,128 | 0.23 | 42,077 | 2.06 | Sandfire Spice Company 71%, Mirage Caravan 29% | 22.8 | 0% | 4.0 |
| rule:adaptive | 1.0 | 363 | 10.6 | 49,682 | 0.16 | 58,129 | 2.06 | Sandfire Spice Company 100% | 10.0 | 0% | 4.0 |
| rule:strong | 1.3 | 365 | 12.6 | 41,574 | 0.17 | 47,061 | 2.06 | Sandfire Spice Company 80%, Mirage Caravan 20% | 11.5 | 0% | 4.0 |
| rule:conservative_investor | 1.1 | 364 | 14.7 | 37,582 | 0.08 | 41,075 | 1.79 | Sandfire Spice Company 100% | 13.8 | 0% | 4.0 |
| rule:dynamic_economist | 1.8 | 357 | 33.3 | 45,343 | 0.09 | 38,108 | 1.79 | Sandfire Spice Company 100% | 17.6 | 0% | 4.0 |
| rule:price_cutter | 1.2 | 360 | 12.6 | 40,414 | 0.14 | 48,457 | 1.33 | Sandfire Spice Company 85%, Mirage Caravan 15% | 10.1 | 0% | 4.0 |
| rule:zone_portfolio | 1.1 | 382 | 18.0 | 52,110 | 0.11 | 50,870 | 1.79 | Sandfire Spice Company 100% | 13.8 | 0% | 4.0 |
| rule:fast_adaptive | 1.2 | 333 | 29.9 | 24,216 | 0.13 | 58,598 | 1.79 | Sandfire Spice Company 100% | 11.2 | 0% | 4.0 |
| rule:high_bidder | 1.1 | 328 | 22.4 | 51,982 | 0.10 | 58,245 | 2.06 | Sandfire Spice Company 97%, Mirage Caravan 3% | 5.2 | 0% | 4.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:champion leads with mean net worth 132,050 and 20 wins in 60 seats, 99% above rule:multi_supplier.
rule:high_bidder is last (mean 667, mean rank 17.9); 0 bots had seats that ended with no store.
Biggest change vs the previous batch: rule:champion +0 mean net worth.
