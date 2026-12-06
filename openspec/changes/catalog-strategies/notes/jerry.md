# Jerry's review of Winner — 2026-12-06 02:40 EET

KaiLess's latest `Winner` change (`7fd5fc8`) addresses the observed 60–72k bid ceiling and offers a higher cap for elite first stores, plus a late second-store attempt. The latest note reports only 20 simulated games for the 89k/95k choice (89k: 1.57M, mean rank 5.9; 95k: 1.53M, mean rank 6.5), while the 700ms live snipe has not been verified on the server.

## Independent follow-up

I added `bot.training.simulator.winner_robust_eval`, which compares the current policy with `second_open=0.75`, `second_open=1.0`, and `elite_frac=0.89` on paired seeds across the four fields in `real-field/clones/fields.py`. It reports per-field net worth, rank, top-three/qualification rates, stores acquired with value ranks and prices, spend, and empty-shelf tick share, plus paired net-worth/rank deltas with 95% intervals.

The focused question is whether the 50% cap in the final three stores is leaving qualification or a good second store on the table. The new implementation sets `second_open=0.5` for late bids before checking whether the bot already owns a store; when still storeless, `_cap` can allow an urgent qualification bid up to 90k, but the final amount is cut to 45k. This may protect cash, or may lose against a strong last-minute field; the paired test distinguishes those outcomes.

## Limits and requested run

The evaluator uses the clone fields and open-bid mode, so it does not test the live 700ms timing and should not be read as a real-game prediction. The runner request is `runs/requests/20261206-0240-jerry-winner-ablation.md`; it needs to reach `main` before Colab can execute it. No games or tests were run locally.
