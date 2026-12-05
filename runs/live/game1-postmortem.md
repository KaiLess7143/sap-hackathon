# Game 1 postmortem (20 teams, 40 stores, 500 ticks; data to tick 468)

Scope: one product (PRODUCE/STANDARD), 7 suppliers (list 18-24), 14 zones (pop 371-664), 3-4 stores/zone. Final-ish (t468) score: Andrei 2.98M, Stefan 1 2.19M, Anise 1.89M, Cumin 1.82M ... UPBee2 424k (19th), UPBee 357k (20th).

## 1. What the top teams did differently
Revenue/tick (tick 10-100 avg, measured from leaderboard) and store choice. "cust" = sum over owned stores of zone_pop * rating / sum(owned ratings in zone) (model from research/strategy/00-CUM..., t=40 zone-stats).

| team | rev/t | cust | stores (id, cap, zones, price paid) |
|---|---|---|---|
| Andrei | 13.3k (16.1k at t150-191, 16.9k at t410-460) | 577 | 26 (520, z01+z03, 34.6k); 35 (470, z04+z14, 52.4k) |
| Stefan 1 | 10.2k | 454 | 15 (610, z06+z14, 90.2k); 07 (420, z05+z13, 6.2k) |
| Cumin House | 8.9k | 396 | 25 (580, z02+z14, 72.0k); 17 (510, z09, 1.1k) |
| moto2 (4th) | 9.1k | 414 | 29 (550, z02+z03, 71.3k); 05 (430, z05, 3.0k) |
| UPBee2 | 5.6k | 285 | 23 (460, z01, 1); 32 (400, z04, 1) |
| UPBee | 4.3k | 220 | 21 (400, z10, 1); 38 (440, z05, 1) |

Finding: revenue per customer is the same for everyone, 22-23 (UPBee2 19.8, UPBee 19.7). That equals 1.5*(1-p/R)*p at p~40, R~65.6. So pricing was NOT the gap. The gap is customers = which stores. Revenue ~= 23 * cust; Andrei has 2.0x our cust.
- Winners hold stores that sit in TWO zones with few owned rivals. Store customer value (t=40): 26=324, 29=301, 22=300, 12=270, 15=260, 02=266, 34=273, 25=263, 36=255, 35=253. Ours: 23=155, 32=129, 21=116, 38=103.
- Capacity is irrelevant: demand is 100-250 units/tick, all shelves 360-680. Zones are everything. Our caps (400-460) were fine.
- Auction prices paid for the good stores: 34k-90k (median ~72k for ">260 cust" stores, but 26 went for 34.6k and 22 for 36.5k). Cheap wins exist: Stefan 1 store 07 (195 cust) 6.2k, Cumin 17 1.1k, Cardamom/Razvan stores 3.
- Value of a customer-tick: ~23 rev, ~11 profit (cost 21/unit, 0.585 units/cust). Store with 300 cust ~3.3k profit/tick; over 500 ticks ~1.6M. A 90k bid pays back in ~27 ticks. Starting balance 100k.
- Andrei's rev/t grows 12.6k -> 16.1k (ratings rising, never stocked out).

## 2. Our stores
- Won at bid 1 each (rounds 14, 23 for UPBee2; 25, 26 for UPBee). Zero contention because the bot used the fallback ("capacity: stores: 40 exceeds cap 32") and bid minimum on the first lots it saw, 8 bids total.
- 100k starting cash stayed unspent the whole game (score at t5 = 104k = 100k + ~4k). Cash with no use.
- UPBee2 z01 (453, 3 owned) + z04 (402, 3 owned): 285 cust, 5.6k/tick. UPBee z10 (382) + z05 (428): 220 cust, 4.3k/tick. Both single-zone stores, mid/low pop.
- Rev/t fell during the live window: UPBee2 6.1k (t19) -> 4.9k (t100); UPBee 4.9k -> 3.8k. Rating fell 3.07 -> 2.65 (UPBee2), 3.0 -> 2.4 (UPBee) = lost share.

## 3. Pricing and contracts
- Price: opened 62, cut to 40-42 in ~2 ticks and stayed (23: 41, 32: 40; UPBee 40/41-42). Supplier list 18-24, contracts at 19 (Drill 03) and 22 (Drill 06/07). Markup ~ 2.0x (40 vs 20). Close to revenue-max (R/2=33 -> 24.7/cust) and profit-optimum (~43). OK, not the problem. No price tracking vs zone rivals.
- Supply too tight: contracted 145-158 units/tick for 2 stores vs modeled willing demand 91 + 78 = 169 at p=40. Inventory ~0-30 every tick (stocked out almost always). Stockout -> rating decay (-0.004/tick-ish, 3.07 -> 2.65 by t100) -> lower share -> that is why rev/cust is 19.8 not 23 and rev/t falls.
- Contract churn: UPBee2 71 POSTs / 64 DELETEs, UPBee 58 / 55 (almost every contract cancelled and re-signed within 2-20 ticks). Total signed value 376k / 287k. Cancel penalty 20% of remaining value: upper bound ~71k and ~54k (all-ACTIVE assumption; a QUEUED cancel refunds 80%). Versus profit ~243k (UPBee2 balance 343k - 100k), so churn may have cost up to ~25% of profit. Suppliers 2 and 3 (list 18) were at 99% capacity, so we paid 19-22.
- Durations 10 ticks (max_contract_fraction 0.1 * playing_ticks 100 = 10). With 500 ticks, 50 is allowed.

## 4. Cost of the tick-100 idle bug
- Both bots stopped acting at t~102 (--playing-ticks 100). Last contracts expired ~t110; revenue flat from t110 (561,972 / 433,054) until the resume at t268. Ratings collapsed 2.65 -> 0.5 (floor) by ~t160.
- Resume (t268-t468): revenue went up only 561,972 -> ~735k (UPBee2, +173k in 190 ticks = ~870/tick) and 433k -> 580k (UPBee, ~750/tick). Ratings still 0.50-0.58 at t460. Death spiral: the bot sizes contracts by demand at rating 0.5, so it orders 4-15 units/tick (50-tick durations), stockouts keep the rating at floor.
- Estimate: conservatively holding 4.9k/tick (UPBee2) and 3.8k/tick (UPBee) for t102-468 (366 ticks) = 1.79M / 1.39M revenue, vs actual +173k / +147k: lost revenue ~1.6M (UPBee2) and ~1.25M (UPBee). At ~45% margin: ~+0.7M / +0.55M score. UPBee2 424k -> ~1.1M (rank 19 -> ~14), UPBee 357k -> ~0.9M (20 -> ~17). Top-3 still unreachable without better stores (item 5.1).

## 5. Top 5 changes for next game
1. Auction targets by store value, not first-seen. Value = sum over store zones of pop_z / n_stores_z (zone-stats lists stores per zone at tick 0), prefer 2-zone stores in zones with 3 stores or high pop (z08=664, z06=597). Evidence: rev ~ 23 * cust across all 20 teams; our 285/220 vs Andrei 577.
2. Spend the 100k. Max bid per store ~50k (budget 100k for 2 stores; both rounds known only as they arrive, so set a threshold: bid up to ~value*180 for value>=250, stop at ~35k for value 150-250, 1-5k for the rest). Winners paid 34-36k for stores 26/22 (value 300+), 72-90k only when contested; 14 low-value lots went for <=10. Fix the 32-store fallback cap ("stores: 40 exceeds cap 32") so the real bidder runs; with 8 bids total we only grabbed rounds nobody wanted.
3. Size contracts to modelled demand + 15%: units = 1.5 * cust * (1 - p/R) per store (cust from zone-stats, R ~ 3 * mean list). Our 145 supply vs 169 demand gave stockouts every tick and a rating slide 3.07 -> 2.65 in 100 ticks. Never let a store hit 0 stock while price < R.
4. Stop contract churn. 64 cancels in 100 ticks (~20% penalty, up to ~71k, ~25% of profit). Sign at the right size once for the max duration (0.1 * playing ticks), never DELETE ACTIVE or QUEUED mid-tick contracts (QUEUED shows until next tick). Keep price ~40-43 (R+c)/2; keep checking rival price via the Δrevenue method.
5. Never idle: run the bot for the real playing_ticks (500) and add a watchdog + auto-restart; if rating drops < 1.5 recover with oversized supply (rating share is quadratic loss: rating 0.5 gives ~5% of zone). Floor 0.5 persisted 190 ticks after resume because the bot sized supply from current (tiny) demand: size from rating-3.0 demand when rebuilding.

Unchecked: contract-cancel loss is an upper bound; counterfactual rank assumes constant revenue; top-3 store values from t=40 ratings; round order/info available to bidders at auction time not verified (zoneNames and shelfCapacity are in the auction event; zone populations from zone-stats).
