# Real-game auction parameter observations (2026-12-06_06-43)

Complete shared 500-tick games included: **9**. Each game is deduplicated using the final scoreboard and exact first-snapshot map; games with fewer than 70% of map stores represented by CLOSED auction events are excluded.

## Observed bot outcomes

| Bot | Games | Top-7 | Median rank | Median score | Median auction spend | Inferred cash after auction | Productive two-store games |
|---|---:|---:|---:|---:|---:|---:|---:|
| winner | 8 | 2/8 (25.0%) | 13.0 | 1046370.0 | 89988.5 | 10011.5 | 6 |
| apex | 8 | 3/8 (37.5%) | 8.0 | 1569185.0 | 51198.5 | 48801.5 | 7 |
| climber | 8 | 1/8 (12.5%) | 11.0 | 1248833.0 | 43636.0 | 56364.0 | 8 |

Productive two-store is defined here as two owned stores each worth at least 50 map-relative customers/tick; this is a descriptive bucket, not proof of quality.

## Conservative parameter tree candidate

The tree scales store quality by percentile within the current map. It keeps first-store spend bounded and protects a late second-store snipe plus a 10k–30k operating float. The ranges below are candidate perturbations only; they are not claimed to improve scores.

1. **No store yet; target store at map percentile 55–85:** test first-bid caps of 60%, 67.5%, and 75% of starting cash. Keep 25–40% for the second store and float.
2. **No store yet; top 15% store and few comparable stores remain:** test 70%, 77.5%, and 85% caps, while preserving at least 10k–30k float.
3. **One store; second target percentile 45–85:** cap at current balance less a 10k–30k float; send the bid in the late snipe window.
4. **One weak store below map percentile 45 with more than 10 rounds left:** do not raise its cap; wait for a map-relative substitute.

## Evidence and limits

- Auction prices and winners come from CLOSED events; store value uses the first map snapshot's zone populations and each zone's number of stores.
- Top-7 is ranked by the final leaderboard. Cash after auction is inferred as starting balance minus our closed auction wins; it is not an authoritative recorded balance.
- Observations cannot show bids never submitted by rivals, private valuations, or why a team chose a bid. Different rosters/maps confound comparisons.
- Before any live parameter update, compare baseline and one parameter dimension at a time using paired seeds on calibrated, passive, aggressive, and replay fields; require at least 100 games/field and a held-out real game.
- No bot code was changed by this analysis.

Detailed rows: `svai/2026-12-06_06-43_auction_observations.csv`. Machine-readable tree: `svai/auction_parameter_tree.json`.
