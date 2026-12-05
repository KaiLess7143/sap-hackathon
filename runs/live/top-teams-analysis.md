# Top-team analysis (game 1 final t500; game 2 live to ~t350)

Method: auction events (last state per roundId), zone-stats (pop, owner, rating), leaderboard deltas. Store value v = sum over its zones of pop_zone / n_stores_zone (same metric as game1-postmortem). Map and 40 stores are identical in both games; auction ORDER is reshuffled each game.

## 1. Auction (top 3 of each game)
| game/team | rank | stores (round idx, v, zones, paid) | spend | sum v |
|---|---|---|---|---|
| G1 Andrei | 1 | 26 (21, 240, 2z, 34.6k); 35 (33, 254, 2z, 52.4k) | 87k | 494 |
| G1 Stefan 1 | 2 | 15 (2, 270, 2z, 90.2k); 07 (39, 200, 2z, 6.2k) | 96k | 470 |
| G1 Anise | 3 | 02 (11, 250, 2z, 78.3k); 28 (31, 126, 1z, 16.7k) | 95k | 376 |
| G2 Nutmeg | 1 | 22 (26, 244, 2z, 48.7k); 07 (37, 200, 2z, 26.4k) | 75k | 444 |
| G2 Clove | 2 | 02 (23, 250, 2z, 54.5k); 23 (36, 113, 1z, 38.2k) | 93k | 363 |
| G2 Ioan 1 | 3 | 11 (33, 264, 2z, 45.1k); 01 (29, 126, 1z, 8.4k) | 54k | 390 |
| G2 Stefan 1 | 4 | 34 (2, 283, 2z, 76.4k); 19 (31, 117, 1z, 18.5k) | 95k | 400 |
Ours G2: Rival Leader 09 (v224, 58.5k)+05 (v107, 7.4k) = v331; Sniper 38+16 (v233, 7.4k); Q Jumper 24+39 (v231, 11.8k); Echipa 13 03+31 (v267, 74k, 1-zone stores); Echipa 14 18+08 (v254, 14k).

- Every top-3 team bought 2 stores (max allowed) and spent 54-96k of the 100k start. All have sum v 363-494. Our bots: v 231-331 (Rival Leader best).
- Top-3 anchor store is a 2-zone store with v 240-264 (26, 35, 22, 02, 11, 15). 6 of 6 anchors are 2-zone. Second store is cheap (6-26k) if 2-zone (07 at 6.2k G1, 26.4k G2) or a 1-zone filler.
- Price: 2-zone stores with v>=240 cleared at median ~60k (range 34.6k-95k). Top-3 paid 34.6-54.5k for them, except Stefan 1 (90k G1, 76k G2) and Anise G1 (78k). Overpayers ranked badly: G2 Stefan 2 95k (rank 20), Octabot 90k (14), Mace 70k (19), Anise 75k (11), Moto1 79k G1/38k+22k G2 (12). Bid above ~55k did not buy rank.
- Timing: no early/late edge. 2-zone prices by decile of order (G1) 85k, 72k, 36k, 54k; (G2) 67k, 63k, 58k, 26k (one lot: 07). Top winners hold idx 21-37 of 40 in both games (G1 21,33,39,11,31; G2 23,26,29,33,36,37). Late rounds have teams already capped at 2 stores / out of cash, so late 2-zone lots go cheaper (07: 6.2k/26.4k; 26: 34.6k; 22: 36.5k G1).
- 1-zone stores: price per v is bad when contested (23: 38k for v113; 06: 57.7k G1 for v149; 27: 35.8k for v118). 1-zone at <10k is fine as filler (17: 1.1k, 01: 8.4k).
- Pair choice: Andrei zones {1,3}+{4,14}; Nutmeg {3,7}+{5,13}: no overlap (4 distinct zones). Clove overlapped z01 and still placed 2nd, so overlap is not fatal but wastes ~113.

## 2. Playing (rev/tick, 50-tick windows)
G1: Andrei 11.5k, 13.8k, 14.9k, 16.3k, 16.4k, 16.9k, 17.2k. Stefan 1 7.8k -> 14.8k. Anise 6.2k -> 10.8k. Cumin 8.1k -> 9.7k.
G2: Nutmeg 10.6k, 11.4k, 11.5k, 11.6k, 11.8k, 12.0k, 12.1k. Clove 8.1k -> 10.8k. Ioan 1 6.6k -> 11.7k. Stefan 1 8.0k -> 10.6k.
Ours G2 (all DECLINE): Sniper 5.5k -> 2.8k; Q Jumper 4.4k -> 2.1k; Echipa 13 5.0k -> 3.4k; Echipa 14 5.1k -> 2.1k; Rival Leader 6.3k -> 7.5k (t150) -> 6.8k.
- Rev per v-point at t0-50: Nutmeg 23.8, Clove 22.4, Ioan 1 16.9 (ramps), Rival Leader 18.9, Sniper 23.5. At the end top teams reach 27-31 per v-point; Sniper falls to 12.
- Score ~ 0.40-0.44 * revenue (+100k start) for everyone: Andrei 3.27M/7.78M, Nutmeg 1.60M/3.91M. Auction spend (54-96k) is only 2-6% of final score, so overpaying 20k for +50 v is cheap, but paying 90k for a v250 store is not better than 45k for the same store.
- Rating is the dominant play signal (zone-stats ratings, mean per team): top teams rise ~+0.005/tick: G2 Nutmeg 3.21 (t50) -> 4.63 (t346); Clove 3.27 -> 4.80; Ioan 1 3.09 -> 4.55; Stefan 1 3.20 -> 4.82. G1 Andrei 3.14 -> 5.0 cap; Stefan 1 hits 5.0 at t400. Ours fall: Sniper 2.90 -> 1.72; Q Jumper 2.82 -> 1.41 (store 39 at 0.50 by t360); Echipa 14 2.78 -> 1.19; Echipa 13 2.83 -> 2.11. Rival Leader rises to 3.50 then flat.
- Our stores' shelf use stays at 11-300 of 400-600 units (usedShelfSpace in market events): chronic under-stocking. Top teams never lose rating, so they never stock out. Revenue growth at top (+15% G2 Nutmeg, +50% Andrei) is rating growth. Rating -> zone share is the compounding term.
- Pricing/supply of top teams is not directly observable (market events show only own stores). Postmortem estimate: rev/cust ~23 for all in G1, so price was equal; the gap is customers (rating x store v).

## 3. Our 5 bots vs top (G2, t~340)
All 5 hold v 134-331 vs 363-444; all 5 have falling ratings (1.2-2.1, except Rival Leader 3.5); revenue 2.1-7.5k vs 10.6-12.1k. Echipa 13 overpaid 1-zone stores (32k+42k for v118+149). Rival Leader is best: only bot with a 2-zone store and stable rating.

## 4. Ranked rule changes
1. Keep stock >= expected demand every tick for the whole game (rating must climb, never fall). Evidence: top ratings +0.005/tick to 4.6-5.0; our four losers -0.003 to -0.005/tick; Sniper revenue -48% (5.5k -> 2.8k) with shelf use 11-300 of 440-520. Worth ~3-4x revenue by t300 (Nutmeg 12.1k vs Sniper 2.8k on v444 vs v233).
2. Auction: bid only on stores with 2 zones and v>=240 (list: 26, 35, 22, 02, 11, 15, 29, 25, 34, 12, 36, 09 (224), 04 (233)). Evidence: 6/6 top-3 anchors are 2-zone v200-270; our 1-zone-only bots have v 231-233 total.
3. Cap bid at ~55k for a v240-270 store (about 200*v). Evidence: top-3 paid 34.6-54.5k; bidders over 65k finished 4th or worse in 6 of 7 cases (Stefan 2 95k rank 20, Octabot 90k rank 14, Mace 70k rank 19, Moto1 79k rank 14/12).
4. Spend most of the 100k: second store budget = remaining cash minus ~5k working capital; prefer another 2-zone store (07 v200 went 6.2k and 26.4k) and wait for rounds idx >= 20 of 40 where rivals are capped at 2 stores (top winners all at idx 21-37). Do not buy 1-zone v<130 above ~10k (Echipa 13: 74k for v267 total, rank 17).
5. Choose the pair with non-overlapping zones (4 distinct zones) when possible: Andrei, Nutmeg did; Clove overlapped z01 and ranked 2nd but wasted 113 of v.
6. Never fall to the 100%-stock-out state: reorder size = demand at current rating * 1.15, sign once for max duration, no cancel/re-sign (postmortem: churn cost ~25% of profit). Evidence: Rival Leader (only bot with stable ratings) earns 2.4x Sniper revenue on 1.4x v.

Unchecked: top-team pricing/supply (not public); store ratings per round-start not tracked; G2 still running (data to t~350 of 500; ranks may shift); auction idx is order of first-seen round events (reconnects could shift it slightly in G2).
