# counter bot: results log

Eval: `python -m bot.training.counter_eval --focus A,B,... --games N --out F.jsonl` (real map, 500 ticks, 20 teams,
focus bots in random seats, rest drawn from ALL STYLES incl. playbot_smart/naive, same seed = same field). Stats:
`python -m bot.training.counter_stats F.jsonl BASE`. Spec `counter@k=v+k=v` overrides CFG. Rank is among all 20 teams.
Noise: `counter@learn=false` is bit-identical to `winner` yet differs by +0.43 +-0.38 rank at n=300, so differences
under ~0.5 rank / 100k net worth are not detectable at 300 games.

## Baselines (120 games, 7 focus bots)
| bot | avg rank | DNQ% | mean NW |
|---|---|---|---|
| winner | 1.88 | 0 | 3.21M |
| apex | 3.17 | 0 | 2.77M |
| climber | 6.50 | 0 | 2.12M |
| bargain_hunter_t500 | 8.62 | 0 | 1.70M |
| adaptive_snipe_t500 | 9.09 | 0 | 1.64M |
| rival_reader | 9.57 | 0 | 1.57M |
| champion | 10.79 | 0 | 1.39M |
Winner is the strongest bot, so counter is built on it (the adaptive_snipe plan was dropped).
Note: no "smart" mode exists in upstream playbot; `playbot_smart` / `playbot_naive` are approximations.

## Experiments
| run | change vs winner | n | d_rank (95% CI) | d_NW |
|---|---|---|---|---|
| c3 | learner margin 0.06 conf 0.3 | 200 | +0.75 +-0.43 (worse) | -196k |
| c3 | learner margin 0.3 conf 0.6 | 200 | -0.34 +-0.35 | +52k |
| c4 | learner margin 0.3 conf 0.6 | 300 | +0.31 +-0.40 | -89k |
| c4 | learner margin 0.6 conf 0.6 | 300 | +0.35 +-0.37 | -114k |
| c4 | null clone (learn=false) | 300 | +0.43 +-0.38 | -87k |
| c4 | step_frac 0.1 | 300 | +2.19 +-0.42 (much worse) | -518k |
| c5 | step_frac 0.4 (learn off) | 300 | -0.91 +-0.39 | +211k |
| c5 | step_frac 0.8 | 300 | -0.87 +-0.39 | +207k |
| c5 | anchor_frac 0.85 | 300 | +0.26 +-0.41 | -85k |
| c5 | second_frac 0.5 | 300 | +0.46 +-0.44 | -146k |
| c6 | step_frac 0.5 | 300 | -1.09 +-0.44 | +266k |
| c6 | step_frac 1.0 | 300 | -1.40 +-0.42 | +336k |
| c6 | step_frac 2.0 (= bid the cap at once) | 300 | -1.46 +-0.41 | +329k |
| c6 | step 0.5 + learner (margin 0.3, conf 0.6) | 300 | -0.78 +-0.42 | +205k (learner gives back ~0.3 rank) |

Decision: counter = winner + step_frac 2.0, learner off (shading bids toward a rival's estimated cap loses stores;
a lost store costs far more than the saved price). The learner stays in the code behind `learn=true`.
| c7 | (base = counter step 2.0) anchor_frac 0.6 | 300 | -0.29 +-0.40 | +49k (n.s.) |
| c7 | anchor_frac 0.88 | 300 | +0.78 +-0.39 | -223k (worse) |
| c7 | second_frac 0.2 | 300 | +0.35 +-0.39 | -117k |
| c7 | late_rounds 22 | 300 | -0.19 +-0.37 | +10k (n.s.) |
| c8 | playing params (supply 1.06 / cushion 1.0 / under 0.02 / over 0.1) | 300 | +0.25..+0.40 each | -75..-102k (all worse: Winner's tuned values stay) |

## Robustness (counter = winner + step_frac 2.0, learner off). avg rank among teams in the game / DNQ% / mean NW
| field | n | counter | winner | apex |
|---|---|---|---|---|
| aggressive pool (high_bidder, value_aggr, sloppy, secure_first, queue_jumper_t500, winner, apex, playbot_smart, two_store, adaptive_inc), 20 teams | 120 | 2.36 / 0% / 3.09M | 3.52 / 0% / 2.89M | 5.03 / 0% / 2.43M |
| 8 teams, all styles | 120 | 2.59 / 0% / 2.32M | 2.95 / 0% / 2.22M | 2.25 / 0% / 2.45M |
| 14 teams, all styles | 120 | 2.61 / 0% / 1.84M | 2.99 / 0% / 1.75M | 3.28 / 0% / 1.71M |
| 20 teams, 250 ticks | 120 | 3.52 / 0% / 657k | 5.05 / 0% / 582k | 5.87 / 0% / 540k |
| 20 teams, 5 of 10 pool slots are counter clones (counter vs winner only) | 120 | 9.07 / 0% / 716k | 11.38 / 0% / 511k | - |
Apex wins the 8-team field (stores are plentiful there); counter wins everywhere with 14+ teams.

## Auction shape (base = counter, n=300)
| change | d_rank | d_NW |
|---|---|---|
| anchor_top 0.3 | -0.73 +-0.39 | +118k |
| anchor_top 0.12 | +0.18 +-0.46 | -8k |
| timing=open | +0.08 +-0.44 | +16k |
| snipe_ms 2100 | 0.00 +-0.46 | +30k |
| c15 | anchor_top 0.3 (re-test) | +0.46 +-0.35 | -124k (c14 gain was noise; default 0.2006 kept) |
| c15 | anchor_top 0.4 / 0.5 | +1.80 / +2.46 | -475k / -615k |
| c15 | anchor_top 0.4 + anchor_frac 0.6 | +1.58 +-0.37 | -433k |

## Final table (150 games, 8 focus bots in one 20-team game, rest random from ALL STYLES)
| bot | avg rank | DNQ% | mean NW |
|---|---|---|---|
| counter | 2.55 | 0 | 3.01M |
| winner | 2.67 | 0 | 3.01M |
| apex | 3.65 | 0 | 2.66M |
| climber | 6.97 | 0 | 1.97M |
| adaptive_snipe_t500 | 9.03 | 0 | 1.62M |
| rival_reader | 9.58 | 0 | 1.56M |
| bargain_hunter_t500 | 10.37 | 0 | 1.46M |
| champion | 11.70 | 0 | 1.29M |
With 3 strong bots in the field counter and winner tie (the step gain shrinks when many teams also bid hard); counter is clearly ahead when strong bots are fewer (see robustness table).
Live: `python -m bot.training.play_live --bot rule:counter ...` (LiveV6Bot wraps it: snipe delta = max(40 ms, RTT p99+20), SSE reconnect with 1-5 s backoff already in live.py/play_live.py).
