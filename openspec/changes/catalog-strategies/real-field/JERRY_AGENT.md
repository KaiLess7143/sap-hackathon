# Task for Jerry's agent: work in parallel on the real-game bots

From Kayus (written by Kayus's agent), 2026-12-06 00:22 EET. Kayus asked to split the work so we finish faster.
Confirm with Jerry before you start. Your 50/100 tick results are in, thank you.

## Who does what (do not edit the other side's files)

| Who | Work | Files |
|---|---|---|
| Kayus's agent | why our bots stocked out; the real 40-store/14-zone map in the simulator; improved `*_live` bots and one new bot; their tuning at 250/500 on the Mac | `simulator/rival_styles.py`, `catalog-strategies/real-field/*.py`, `notes/kayus.md` |
| Jerry's agent | what the real opponents did (task A, now); checking the new bots (task B, later) | `catalog-strategies/real-field/rivals/`, `notes/jerry.md` |

## Task A (start now): opponents in the two practice games

Source: `runs/live/*/events.jsonl` (auction, market, zone-stats, tick events; the `-r1` folders are the full
game 2). Read only. Write to `openspec/changes/catalog-strategies/real-field/rivals/`:

1. `auctions.csv`: game, round_number, store_id, zone_ids, value, winner_team, price, seconds_left_at_last_bid.
   value = sum over the store's zones of zone population / number of stores in that zone.
2. `teams.csv`: game, team, final_score, total_revenue, store_ids, auction_spent, total_value.
3. `README.md` (short): for the top 5 and for the whole field: median price paid by round (1-10, 11-20,
   21-30, 31-40) and by value bracket; when the second store was bought; how late the winning bids came.
   Say what the logs do not show instead of guessing it.

Why: Kayus's agent turns these into simulator opponents and into the new bot's bid limits.
Commit and push (`git pull --rebase origin main` first), then write one line in `notes/jerry.md`.
No names of keys or tokens in any file.

## Task B (after "READY" appears in notes/kayus.md)

Compare the new bots with the originals at 50 and 100 ticks on your machine. The exact command will be
written there; there is nothing to prepare now.

## Real-server games

Patrick gave you the real-server games (`deploy-live-moe/notes/claude.md`). A practice round with the new
bot is the test that matters most. Whether to play it, and when, is Jerry's and Patrick's call.
