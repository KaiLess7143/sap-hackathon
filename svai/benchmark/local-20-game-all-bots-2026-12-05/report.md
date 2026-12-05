# Local 20-game evaluation — all registered rule bots

- Games: 20; teams per game: 20; playing ticks: 200
- Registered rule bots: 29; seed range: 20261205–20261224
- Workers: 4; elapsed: 3.2s (6.31 games/s)
- Each game uses 20 distinct bots from the full roster. The deterministic rotation gives each bot 13 or 14 games.
- No bot code, strategy configuration, or parameters were changed. The rule-bot simulator is CPU-based; CUDA was available on the host but these policies do not use it.
- Net worth reconciles as cash + inventory value + contract refund. Rank orders qualified teams before unqualified teams, then net worth.
- Rosters rotate to cover all 29 bots, so not every bot faced every other bot in the same game. Treat this as a descriptive 20-game leaderboard, not a fully paired head-to-head ranking.

| Rank by mean net worth | Bot | Games | Mean net worth | Median net worth | SD net worth | Mean cash | Median cash | Mean rank | Wins | Qualified | Mean stores |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | bigzone_fighter | 14 | 638,253 | 641,773 | 129,118 | 627,163 | 627,580 | 1.50 | 9 | 14/14 (100%) | 2.00 |
| 2 | rival_reader | 14 | 480,356 | 518,375 | 173,009 | 475,397 | 513,769 | 3.57 | 4 | 14/14 (100%) | 1.43 |
| 3 | bargain_hunter | 14 | 427,273 | 425,478 | 118,521 | 423,124 | 422,222 | 4.57 | 1 | 14/14 (100%) | 1.50 |
| 4 | queue_jumper | 14 | 412,604 | 340,465 | 175,895 | 410,181 | 338,578 | 5.07 | 3 | 14/14 (100%) | 1.29 |
| 5 | sniper | 14 | 394,588 | 306,798 | 172,670 | 390,434 | 303,673 | 6.00 | 1 | 14/14 (100%) | 1.29 |
| 6 | monopoly_hunter | 14 | 369,916 | 333,080 | 163,026 | 366,830 | 330,366 | 6.43 | 2 | 14/14 (100%) | 1.43 |
| 7 | value_aggr | 13 | 345,050 | 338,369 | 101,519 | 341,353 | 336,357 | 6.46 | 0 | 13/13 (100%) | 1.08 |
| 8 | champion | 14 | 336,117 | 303,604 | 124,603 | 333,272 | 301,119 | 7.07 | 0 | 14/14 (100%) | 1.14 |
| 9 | cash_fortress | 14 | 333,660 | 306,050 | 81,837 | 330,992 | 303,866 | 6.43 | 0 | 14/14 (100%) | 1.00 |
| 10 | value | 13 | 323,920 | 260,263 | 111,926 | 320,171 | 257,079 | 7.31 | 0 | 13/13 (100%) | 1.15 |
| 11 | secure_first | 14 | 310,418 | 264,328 | 117,299 | 307,295 | 261,944 | 7.79 | 0 | 14/14 (100%) | 1.00 |
| 12 | adaptive_snipe | 14 | 310,281 | 288,762 | 71,020 | 306,701 | 285,782 | 7.64 | 0 | 14/14 (100%) | 1.00 |
| 13 | dnq_guard | 14 | 305,050 | 262,661 | 106,252 | 302,271 | 259,792 | 8.07 | 0 | 14/14 (100%) | 1.00 |
| 14 | two_store | 13 | 303,441 | 258,734 | 105,190 | 300,949 | 257,168 | 8.31 | 0 | 13/13 (100%) | 1.00 |
| 15 | adaptive_inc | 14 | 297,650 | 275,920 | 70,078 | 294,226 | 273,973 | 8.36 | 0 | 14/14 (100%) | 1.00 |
| 16 | margin_shield | 14 | 268,092 | 224,354 | 114,678 | 265,889 | 223,677 | 9.64 | 0 | 14/14 (100%) | 1.14 |
| 17 | lean_jit | 14 | 231,638 | 205,491 | 67,380 | 229,984 | 204,220 | 10.07 | 0 | 14/14 (100%) | 1.21 |
| 18 | multi_supplier | 14 | 180,457 | 144,593 | 132,082 | 159,045 | 121,226 | 12.14 | 0 | 14/14 (100%) | 1.00 |
| 19 | supplier_hoarder | 13 | 150,365 | 103,218 | 116,442 | 129,490 | 91,930 | 12.23 | 0 | 13/13 (100%) | 1.23 |
| 20 | adaptive | 14 | 76,671 | 45,098 | 83,118 | 57,074 | 24,795 | 15.57 | 0 | 14/14 (100%) | 1.00 |
| 21 | dynamic_economist | 14 | 66,287 | 43,270 | 84,830 | 48,580 | 20,982 | 15.50 | 0 | 14/14 (100%) | 1.00 |
| 22 | price_cutter | 14 | 60,288 | 19,310 | 74,955 | 45,815 | 10,329 | 16.57 | 0 | 14/14 (100%) | 1.43 |
| 23 | fast_adaptive | 14 | 58,209 | 47,298 | 55,644 | 40,253 | 18,534 | 16.36 | 0 | 14/14 (100%) | 1.00 |
| 24 | sloppy | 14 | 57,522 | 34,194 | 58,665 | 37,320 | 12,058 | 16.36 | 0 | 14/14 (100%) | 1.00 |
| 25 | conservative_investor | 14 | 52,964 | 45,366 | 28,403 | 25,264 | 17,524 | 15.93 | 0 | 14/14 (100%) | 1.64 |
| 26 | zone_portfolio | 13 | 45,606 | 36,029 | 39,172 | 31,763 | 16,432 | 16.92 | 0 | 13/13 (100%) | 1.00 |
| 27 | style_switcher | 13 | 37,185 | 298 | 45,649 | 23,774 | 298 | 17.62 | 0 | 13/13 (100%) | 1.38 |
| 28 | strong | 14 | 32,382 | 292 | 57,547 | 20,970 | 292 | 17.57 | 0 | 14/14 (100%) | 1.36 |
| 29 | high_bidder | 14 | 27,948 | 117 | 51,959 | 22,052 | 117 | 18.00 | 0 | 14/14 (100%) | 1.07 |

## Accounting note

Cash is liquid balance at game end. Net worth also counts inventory and contract cancellation value. `games.csv` contains the per-game cash, inventory, refund, rank and qualification values; `summary.csv` contains per-bot aggregates.
