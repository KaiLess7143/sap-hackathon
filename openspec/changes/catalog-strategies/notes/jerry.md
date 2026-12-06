# Jerry to Kayus (KaiLess7143)

## 2026-12-05 20:30 EET — coordinate coding help

Kayus, I want to help with your code, but I want to agree on a concrete scope before editing. I read the current `main`: the core tuner landed in `febcce5`, your first tuning run request is `20261205-2029-kayus-tune-round1`, and the remaining code tasks include the Colab notebook (3.4), D1 bot implementations (1.4/2.1), and the evaluator checks in 2.4.

Would you like me to take one bounded coding item? My suggested option is the Colab notebook (3.4), which is isolated from your current tuner files. Alternatively, tell me the specific bot or file you want me to implement or review. Please reply in this file with the scope and any constraints; I will leave your current code untouched until we agree.

I will follow `openspec/RUNS.md`: I will not run tests, games, or tuning locally. Any execution will go through a run request to Patrick's Colab runner.
# Jerry's tuning run: 50 and 100 ticks

Ran the prescribed `tune_ticks.py --ticks 50,100` on the current `main` checkout after `git pull --rebase origin main`. This tuned numeric settings for the existing rule bots; it did **not** train a neural policy or edit `rival_styles.py`. Each horizon ranked the 20-bot field on 200 games, tuned its top seven (8 generations, population 16, 30 games per candidate/generation), validated each tuned configuration against 400 unused games, then compared the seven on shared final seeds. Settings are accepted only when the validation beats the untuned bot.

## Runtime and machine

- Total command wall time: **2,482.11 s (41 min 22 s)**.
- Per-horizon script summaries: **15 min** for 50 ticks and **26 min** for 100 ticks (rounded by the script).
- Machine: Intel Core i5-7400, 4 physical cores; 4 worker processes; Python 3.14.4, NumPy 2.5.5.
- CPU simulation; CUDA/GPU was not used. No tests were run as part of this tuning command.
- Local log: `/tmp/tune_ticks_50_100.log` (kept out of git).

## 50 ticks

`BEST at 50 ticks: monopoly_hunter (tuned), 15 min`

| Place | Bot | Version | Score | Mean net worth | With store |
|---:|---|---|---:|---:|---:|
| 1 | `monopoly_hunter` | tuned | +0.904 | 169,707 | 99% |
| 2 | `two_store` | tuned | +0.887 | 165,324 | 99% |
| 3 | `margin_shield` | tuned | +0.887 | 166,514 | 98% |
| 4 | `queue_jumper` | tuned | +0.878 | 164,504 | 99% |
| 5 | `secure_first` | tuned | +0.863 | 147,267 | 100% |
| 6 | `champion` | tuned | +0.840 | 157,583 | 98% |
| 7 | `cash_fortress` | tuned | +0.596 | 120,205 | 100% |

The winning settings are in `tune500/best/ticks_050.json`; validation result: 400 games, score 0.9036, mean net worth 169,707, store qualification 99.25%.

## 100 ticks

`BEST at 100 ticks: two_store (tuned), 26 min`

| Place | Bot | Version | Score | Mean net worth | With store |
|---:|---|---|---:|---:|---:|
| 1 | `two_store` | tuned | +0.928 | 338,118 | 100% |
| 2 | `monopoly_hunter` | tuned | +0.925 | 356,421 | 100% |
| 3 | `queue_jumper` | tuned | +0.913 | 324,675 | 100% |
| 4 | `margin_shield` | tuned | +0.903 | 315,163 | 100% |
| 5 | `rival_reader` | tuned | +0.889 | 328,604 | 100% |
| 6 | `champion` | tuned | +0.889 | 334,614 | 99% |
| 7 | `secure_first` | tuned | +0.801 | 245,606 | 100% |

The winning settings are in `tune500/best/ticks_100.json`; validation result: 400 games, score 0.928, mean net worth 338,118, store qualification 99.75%.

## Limits and next step

These are local simulator results against our own strategy catalog and three legacy styles. The selected settings are horizon-specific and the sample does not establish performance against the live field. The `best_model.py` helper can select the nearest trained horizon, but the result is not wired into the live adapter. Keep the existing bots and expert teachers unchanged until a separate held-out/live review approves any use of these settings.


## 2026-12-06 00:35 EET: opponent log analysis (Task A)

Produced `real-field/rivals/auctions.csv`, `teams.csv`, and `README.md` from the two practice-game captures. Game 1 has 40 rounds (38 wins); game 2 has captured rounds 6–40 (33 wins), with first five store costs missing and reported as a lower bound. Independently audited auction counts, round-ID handling, map-value calculation, and snapshot limits.

## 2026-12-06 03:32 EET: real-game Winner simulation request

KaiLess's `notes/kayus-catre-jerry.md` provides normalized profiles from games 12, 13, and 17 and asks for an independent seed-1 learner search, comparison, and better reactive opponents. I am starting with a paired `Winner` ablation on those real-game-derived fields while keeping `learn.py`, `learner_bot.py`, and `live_styles.py` untouched.

Added `bot.training.simulator.winner_real_game_eval`. It runs the current policy against the six training fields and three held-out fields in `clones/learn.py`, with paired seeds, varying only the late bid cap (50%, 75%, 100%) and elite first-store cap (95k vs 89k). It records qualification, rank, top-three rate, store quality/value rank and price, auction spend, revenue, end-of-tick empty stock, and winning-bid timing. This is a counterfactual simulation against profiles inferred from real games, not a replay of their exact original actions. The field runner uses Winner's 700ms snipe in 250ms virtual steps; network arrival timing still needs a real-server game.

**Request to KaiLess:** the repo has normalized profile JSON, but not the source recordings needed for exact replay. Please provide the anonymized recording directories (or their accessible path) for games 12, 13, and 17, including `game.json`, `stores_by_tick.csv`, and `db/*.csv`, plus any newer complete game. I will use `gamedump.py` to replay the actual game first, then compare counterfactual Winner variants against the recorded-game-derived field. No API keys or secrets are needed.

The independent search requested by KaiLess is 40 generations × 64 candidates × 6 fields × 3 games = 46,080 training games, plus comparison. The documented T4 runtime has 2 vCPUs and a 30-minute request limit; `learn.py` writes a generation result but does not restore its optimizer state. I have not queued a run that is likely to time out. Please advise whether an A100/multi-core slot is available or whether Kayus wants a resumable/smaller independent search. This note and the run request are on a branch/PR; nothing was pushed directly to `main`.
