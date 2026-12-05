# Opponent auction analysis: two practice games

Source: captured `runs/live/*/events.jsonl` logs, with the initial `/game/state` snapshot used only to identify five stores already owned before practice game 2’s captured auctions. Values use `population / store count in zone`, summed across the store’s zones. Round numbers are chronological: game 1 has all 40 rounds; game 2 numbers its 35 captured auctions as rounds 6–40 because the initial AUCTION/tick-0 state already had five stores owned.

## practice_1

Observed 40 auction rounds; 38 had a winning bid; 20 teams on final leaderboard. Top five by final score: Andrei, Stefan 1, Anise House, Cumin House, Sumac House.

### Median winning price by round window

| Round | Top 5 | Whole field |
|---|---:|---:|
| 1–10 | 90,242 (1 wins) | 9,326 (10 wins) |
| 11–20 | 65,332 (4 wins) | 56,270 (10 wins) |
| 21–30 | 31,999 (2 wins) | 27,538 (8 wins) |
| 31–40 | 16,716 (3 wins) | 32,313 (10 wins) |

### Median winning price by store value

| Value bracket | Top 5 | Whole field |
|---|---:|---:|
| <100 | n/a (0 wins) | 9,324 (2 wins) |
| 100–149.99 | 16,716 (3 wins) | 5,792 (21 wins) |
| 150–199.99 | 6,205 (1 wins) | 24,800 (2 wins) |
| 200–249.99 | 46,624 (2 wins) | 47,556 (4 wins) |
| ≥250 | 75,194 (4 wins) | 78,348 (9 wins) |

### Second store and observed bid timing

| Top-five team | Second store | Median seconds left at last matching open snapshot |
|---|---|---:|
| Andrei | round 34 | 4.5 s (2 observed bids) |
| Stefan 1 | round 40 | 0.0 s (1 observed bids) |
| Anise House | round 32 | 0.2 s (2 observed bids) |
| Cumin House | round 17 | 5.6 s (2 observed bids) |
| Sumac House | round 28 | 1.4 s (2 observed bids) |
| Whole field | — | 0.6 s (33/38 winning bids observed) |

## practice_2

Observed 35 auction rounds; 33 had a winning bid; 20 teams on final leaderboard. Top five by final score: Nutmeg House, Clove House, Ioan 1, Stefan 1, Byte M3 Pro.

### Median winning price by round window

| Round | Top 5 | Whole field |
|---|---:|---:|
| 1–10 | n/a (0 wins) | 5,487 (5 wins) |
| 11–20 | n/a (0 wins) | 7,334 (10 wins) |
| 21–30 | 48,681 (3 wins) | 36,598 (8 wins) |
| 31–40 | 38,239 (5 wins) | 32,343 (10 wins) |

### Median winning price by store value

| Value bracket | Top 5 | Whole field |
|---|---:|---:|
| <100 | n/a (0 wins) | 8,960 (1 wins) |
| 100–149.99 | 18,499 (3 wins) | 7,300 (19 wins) |
| 150–199.99 | 26,447 (1 wins) | 32,364 (2 wins) |
| 200–249.99 | 48,681 (1 wins) | 53,586 (4 wins) |
| ≥250 | 54,451 (3 wins) | 67,724 (7 wins) |

### Second store and observed bid timing

| Top-five team | Second store | Median seconds left at last matching open snapshot |
|---|---|---:|
| Nutmeg House | round 38 | 2.2 s (1 observed bids) |
| Clove House | round 37 | 2.9 s (2 observed bids) |
| Ioan 1 | round 34 | 0.2 s (2 observed bids) |
| Stefan 1 | round 32 | n/a s (0 observed bids) |
| Byte M3 Pro | round 33 | 0.2 s (1 observed bids) |
| Whole field | — | 0.7 s (22/33 winning bids observed) |

### Second-store timing by team

| Team | Final rank | Second store |
|---|---:|---|
| Andrei | 1 | round 34 |
| Stefan 1 | 2 | round 40 |
| Anise House | 3 | round 32 |
| Cumin House | 4 | round 17 |
| Sumac House | 5 | round 28 |
| Stefan 2 | 6 | round 39 |
| Clove House | 7 | round 35 |
| moto2 | 8 | round 36 |
| Nutmeg House | 9 | not observed |
| Wildcard2 | 10 | round 37 |
| Cardamom House | 11 | round 7 |
| Mace House | 12 | round 38 |
| Fennel House | 13 | round 27 |
| Moto1 | 14 | not observed |
| Wildcard1 | 15 | round 5 |
| Octabot | 16 | round 11 |
| Razvan2 | 17 | round 18 |
| Razvan 1 | 18 | round 16 |
| UPBee2 | 19 | round 23 |
| UPBee | 20 | round 26 |

### Second-store timing by team

| Team | Final rank | Second store |
|---|---:|---|
| Nutmeg House | 1 | round 38 |
| Clove House | 2 | round 37 |
| Ioan 1 | 3 | round 34 |
| Stefan 1 | 4 | round 32 |
| Byte M3 Pro | 5 | round 33 |
| Sumac House | 6 | round 28 |
| Andreea (Andrei era ocupat) | 7 | round 36 |
| Fennel House | 8 | round 29 |
| Ioan 2 | 9 | round 40 |
| Anise House | 10 | not observed |
| Octabot | 11 | round 20 |
| Rival Leader | 12 | round 11 |
| Moto1 | 13 | round 39 |
| Cardamom House | 14 | round 22 |
| Mace House | 15 | not observed |
| Sniper | 16 | round 17 |
| Echipa 13 | 17 | round 13 |
| Q Jumper | 18 | round 16 |
| Echipa 14 | 19 | round 7 |
| Stefan 2 | 20 | round 8 |

## Reading the results

- `seconds_left_at_last_bid` is estimated from the last captured OPEN auction snapshot whose leader and price match the final result. Logs do not record exact bid submission timestamps; values are sampling bounds/estimates, not exact bid times. Blank CSV cells mean no matching pre-deadline snapshot was captured.
- `practice_1` logs are split across initial and resume sessions; auctions were merged and deduplicated by round ID. The initial capture has auction rounds 1–40; the resume logs provide later ticks/final leaderboard and map ownership.
- `practice_2` auction capture begins at round 6 (round IDs 86–120); rounds 1–5 and their winning prices are absent; rounds 6–40 are numbered from the observed order after the five already-owned stores in the initial `/game/state` (IDs 3, 15, 18, 34, 37). `auction_spent` in `teams.csv` is only observed spend (a lower bound) for this game. Second-store timing uses that initial ownership snapshot plus captured auction wins.
- The logs show final scores, revenue, store ownership, populations and auction outcomes. They do not expose rivals’ bid histories between snapshots, their private valuation formulas, exact balance trajectory for every tick, or the reasons behind their decisions. Do not interpret auction price as the winner’s internal value.
