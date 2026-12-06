# Winner research using real-game-derived fields — 2026-12-06 03:32 EET

## KaiLess's data and request

KaiLess committed normalized opponent profiles for practice games 12, 13, and 17. He asked for an independent seed-1 training search, a comparison of both searches on held-out fields, and work on reactive opponents in a new file. His note says his seed-0 search was still running. No raw source recordings are currently in the repository.

## Work prepared

Added `bot/training/simulator/winner_real_game_eval.py`, leaving KaiLess's active `learn.py`, `learner_bot.py`, and `live_styles.py` unchanged. The evaluator compares four Winner settings on paired seeds in six training fields and three held-out fields defined by `clones/learn.py`:

- current settings
- 75% or 100% of the late-round bid cap
- 89k instead of 95k for an elite first store

For each field it reports mean/median net worth, score relative to the field, rank, qualification/top-three rates, number and value rank of stores bought, auction spending, revenue, end-of-tick empty stock, and winning-bid timing. It also reports paired differences with 95% intervals. The simulation uses opponents modeled from real-game profiles; it does not replay the exact original teams' actions. The field runner invokes Winner's 700ms snipe in 250ms virtual steps, but cannot verify network latency or server arrival timing.

The Colab request is `runs/requests/20261206-0332-jerry-winner-real-games.md`, split into training-derived and held-out groups. It needs to reach `main` before the runner can execute it.

## Exact replay data requested

I asked KaiLess for anonymized source recording directories for games 12, 13, and 17 (or their accessible location), including `game.json`, `stores_by_tick.csv`, and `db/*.csv`, plus any newer complete game. Those are needed by `gamedump.py` to validate an exact recorded replay before counterfactual variants are interpreted.

## Compute limit on the independent search

The requested seed-1 search is 40 × 64 × 6 × 3 = 46,080 training games, before its comparison. The documented T4 runtime has 2 vCPUs and a 30-minute request cap. `learn.py` writes a result each generation but does not restore optimizer state, so splitting the exact search into requests would restart it. I asked KaiLess whether an A100/multi-core slot is available or whether he prefers a resumable or smaller search. No run has been launched yet.
