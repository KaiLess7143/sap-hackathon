# RL next steps for `sv_commits` (`bot/training/`)

Branch `sv_commits` at `68b66ca` is the base. Read `bot/training/RUN_STATUS.md` and the SpiceRush `docs/GAME_MANUAL.md` first. Follow the repo's `CLAUDE.md` workflow: one feature branch per task, a PR into `main`, no force-push.

## Problem

The policy trains only against the weak `HeuristicBot` pool. The `gpu_finetune.yaml` and `gpu_actor_finetune.yaml` configs set `heuristic_weight: 1.0` and `self_play_weight: 0.0`. The policy is an MLP that sees only the current tick, so it cannot adapt to a rival's habits. In the competition we play unknown bots written by other teams, so a policy that only beats `VARIED_CONFIGS` proves little.

`StrongBot` (`simulator/strong_bot.py`) is the bot we deploy until a policy beats it. Do not change its parameters in these tasks.

## Tasks, in order

### 1. Harder and more varied training opponents

1. **Add `StrongBot` to `League`** (`league.py`). Add a `strong_weight` next to `heuristic_weight`, `self_play_weight` and `random_weight`, normalised the same way. `StrongBot` uses `decide_auction`, not `decide_bid`; `compare.py` already runs it as a rival, so copy that pattern. Make every train config read the new weight, defaulting to `0.0` so old configs still load.
2. **Turn self-play on** in a new config `configs/gpu_league_finetune.yaml`, copied from `gpu_actor_finetune.yaml` with this league:
   ```yaml
   league:
     heuristic_weight: 0.4
     strong_weight: 0.3
     self_play_weight: 0.3
     random_weight: 0.0
     max_snapshots: 10
     snapshot_every_n_updates: 10
   ```
   Train it with `--resume` from the expert-pretrained checkpoint (`checkpoints/expert_pretrain.pt`), so the first snapshot is the pretrained policy, not a random one.
3. **Add more rival styles** as new classes in `simulator/` beside `heuristic_bot.py`, each a plain rule bot with the same interface:
   - **all-in bidder**: bids most of its cash on the best 2-zone store
   - **price cutter**: prices 25–30 to steal rating
   - **supplier hoarder**: offers list price + 3–5 on the cheapest supplier, using its full capacity
   - **multi-supplier**: splits orders across 3 suppliers
   - **style switcher**: changes price and bid style halfway through the game
   - **sloppy**: overbids, sets no price for the first few ticks, overorders

   Before adding a bot to the league, run it alone in the simulator: it must finish a game without exceptions or rejected actions. Then play the bots against each other and check that their scores differ; bots that all score the same are too alike.

**Done when:** `compare.py --strong-rivals 3` reports the policy's mean net worth and rank against 3 `StrongBot`s over at least 50 episodes, for the pretrained checkpoint and the fine-tuned one.

### 2. Rival memory as input features (no new architecture)

Add per-rival summary features to `encode_observation` in `env.py`, and update `OBS_DIM`. Use only information the real server makes public:

- each rival's auction bids so far: count, mean, maximum, scaled by `starting_balance`
- each rival's balance and its per-tick change; the public leaderboard shows `balance` and `totalRevenue` for every team (check what `Engine` already tracks; add revenue tracking if missing)
- each supplier's `usedCapacity` averaged over the last 5 ticks

Order rivals the same way every tick, for example by team id, and pad up to the maximum number of opponents. Never read private rival state (their contracts, stock or prices) unless the matching `GameRules` visibility flag is on: the real server hides it.

Changing `OBS_DIM` invalidates every checkpoint, so re-run `pretrain.py` and then the task 1 fine-tune.

**Done when:** the regression tests still pass, plus one new test that checks the features against a hand-computed game. Compare results with and without the features on the same seeds.

Try a recurrent policy (GRU over the last K ticks) only if these features do not improve the policy against the task 1 league. Do not start with a transformer.

### 3. GPU, optional

The policy is a small MLP; the CPU-bound simulator dominates the run time, so CPU training is acceptable. To use the GTX 1050 Ti, the session needs `/dev/nvidia*` (start the container with `--gpus all`). Measure updates per minute on CPU and GPU before choosing.

## Deployment rule

Port a learned policy into the Go bot only if it beats `StrongBot` on mean net worth over at least 50 fixed-seed episodes with `--strong-rivals 3`, and then in a match on the real server. Otherwise we deploy `StrongBot`'s rules.

## Report back

Add to `RUN_STATUS.md` the configs you ran, the seeds and checkpoint paths, and a table of mean net worth and mean rank: pretrained policy, fine-tuned policy and `StrongBot`, each against weak rivals and against `--strong-rivals 3`.
