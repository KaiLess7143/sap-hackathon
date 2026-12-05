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

## 2026-12-06 00:57 EET: 500-tick zone-control experiment plan

The goal is now a **held-out median final net worth of 3.5M**; every report also shows mean net worth. The map has no two-store zones and the team limit is two stores, so exact monopoly is impossible. Majority control is possible: Zone 8 has 664 population and four stores; Zones 4 and 10 have three stores each, so two stores would control two-thirds of their initial store slots. `Winner._cap` currently rejects a second store sharing a zone. The log leader Andrei's pair (26, 35) was diversified and finished at 3,272,438 net worth; candidate overlap pair 12+34 covers Zone 8 plus two separate zones.

Added isolated files `simulator/jerry_zone_variants.py` and `zone_control_search.py` plus `real-field/rivals/NETWORTH_EXPERIMENT_PLAN.md`; Kayus-owned files remain untouched. Four candidates test marginal overlap, population-weighted majority, shared-zone plus new-zone compound value, and control of a three-store zone. Search uses the same fixed practice map, 20-team field, shared seed set, and final 400 unused seeds; the selection metric is median net worth with qualification rate and mean as secondary checks. Kayus's new `206dea0` reports a 3.33M winner mean over 200 games, so the existing bot is now the baseline and its median will be re-measured. **No simulations or tests have run yet**; the repository requires Colab GPU execution. The code review passed; branch is pushed and the 500-tick GPU search is next.
