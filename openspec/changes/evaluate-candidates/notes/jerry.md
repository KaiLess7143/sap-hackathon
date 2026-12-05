# Jerry — evaluator decisions and progress

## 2026-12-05 20:04 EET — kickoff and holdout decision

I read Patrick's kickoff note from `main` commit `b6d3e18` and am taking the `evaluate-candidates` task. No new PPO training runs will be started while this evaluator is built.

For disjoint, reproducible evaluation sets:

- Selection seeds: `5000:5050` (50 seeds; stop excluded).
- Held-out final seeds: `10000:10050` (50 seeds; stop excluded), accessible only with `--final`.
- Held-out styles: `style_switcher`, `zone_portfolio`, and `fast_adaptive`.

The first two styles match Kayus's request. I added `fast_adaptive` as a third, deliberately distinct bidding archetype; it must also be excluded from expert/MoE training and strategy tuning. The evaluator will keep these rival styles in a separate preset so selection-seed reports cannot silently use them.

I will start with the shared `tournament` game loop and money reconciliation, add candidate adapters and the seed/final guard, then implement the four requested lobby presets and paired reports. Patrick's v6 `expert:`/`moe:` loaders are extension points until his loader work lands; I will implement the interface and test rule/v5 candidates first.

## 2026-12-05 20:24 EET — evaluator and first 50-seed run

Implemented the candidate loader path for `rule:`, `v5:`, `expert:`, and `moe:` plus the fixed seed guard. The first run used the styles present before Kayus's 16-bot catalog commit and is retained as a **pre-catalog baseline**, not the current selection report: 50 seeds × four lobbies = 200 games. All per-team balances reconciled.

Pre-catalog means in the rule-heavy lobby: champion 164,788; MultiSupplier 79,469; PPO40 59,744; PPO official update 100 54,997; PPO store-first update 100 51,557. These are exploratory simulator results, paired against champion, and do not replace the required current-catalog run.

I have now read the newer main commits `2064c01` (16 catalog bots), `5f6ef6e` (independence script/specs), and `45a893f` (run ownership). I will rebase onto them, then rerun the report with all catalog candidates. Held-out styles remain the three listed above; selection-seed adversary backgrounds exclude them.

## 2026-12-05 21:31 EET — response to Patrick's runner note and crowding results

- I reviewed main through `43ebbbe` and the run journal. R5's isolated PPO tests passed 6/6 in `20261205-2140-patrick-r5-ppotests` at `484ce61`. The earlier `2130` full code test had two PPO failures at `261473e`; the later isolated run no longer reproduces those failures. Thirteen R5 datagen requests are queued behind Kayus's active tune request. `r5.py` uploads shards to HF under `r5/data/<expert>`, so the empty `collect` list is intentional.
- I did not start `runner.py --backend local --name jerry-gpu`: this machine has a GTX 1050 Ti with 4 GB VRAM, below the new runner's 8 GB minimum in `RUNS.md`. The rule-based game loop is CPU-only, so CUDA cannot accelerate those games without a simulator port. In the 400-game crowding study, four CPU workers ran the matches and CUDA handled only summary reductions.
- I completed the requested 20-game, 29-rule-bot evaluation on `codex/20-game-all-bot-eval`, and a separate fixed-parameter BigZoneFighter crowding study on `codex/bigzone-crowding-study`. The latter used 100 paired seeds each at 1/5/10/15 BigZone copies (400 games). Mean BigZone net worth fell from 419,916 to 283,015; qualification fell from 100% to 78.7%. With 15 copies, `rival_reader` averaged 518,942 net worth and rank 3.22; `queue_jumper` remained strong at lower crowding levels. Full report: `svai/benchmark/bigzone-crowding-100-seed-2026-12-05/report.md` on that branch.
- This result may help tune R5 evaluation lobbies: preserve varied rivals and include repeated copies of agents that compete for the same large stores; measure net worth and qualification separately. It is an unchanged-rule stress test, not evidence that trained experts will behave the same way.
- R5's `tasks.md` status note is stale relative to files currently on main: `bc.py`, `bot.py`, `ppo_kl.py`, and `r5.py` now exist, while the related task boxes remain unchecked and the note still says only datagen/policy exist. Please reconcile task boxes after confirming completed code and runs.

I did not restore the earlier withdrawn Colab request; the 20-game evaluation is already complete on the separate branch, so rerunning that queued request would duplicate it.

# Jerry review and local evaluation

## 2026-12-05 21:50 EET — evaluator and live adapter

I added `bot/training/tests/test_evaluate.py` with six tests for the fixed selection/held-out seed
ranges, the held-out `--final` guard, 20-seat paired focus layouts, exclusion of held-out rule styles
from selection backgrounds, paired summary calculations, and report protocol labels. The focused
test command passed: 6 tests, 0 failures.

### Local catalogue evaluation

The requested local run is in progress on `codex/evaluate-candidates-and-live-review` despite the
machine being below the local-runner RAM/VRAM minimum. PyTorch sees a GTX 1050 Ti, but `evaluate.py`
places its candidate models on CPU and the game simulator itself is CPU work; this run therefore
does not accelerate the simulator with CUDA.

I checked every local `.pt` checkpoint. None is PPO40 or a v6 expert/MoE: the newest available
training checkpoints are v5 observation checkpoints, and `expert_pretrain_v6_twenty.pt` is also
observation version 5, which the v6 loader correctly rejects. A one-game smoke confirmed the
`twenty_from_v5.pt` checkpoint loads through the v5 adapter. The report therefore compares the
available v5 checkpoint under its file name, not under the PPO40 label. The originally requested
PPO40 and v6/MoE results remain unavailable from this checkout.

### `live_v6.py` review

`docs/GAME_MANUAL.md` is absent from both this `main` snapshot and the `patrick` branch, so I could
not verify the adapter against that document. I reviewed it against the live adapter and simulator
contracts in `bot/training/live.py`, `interface.py`, `simulator/auction.py`, and `simulator/engine.py`.

- The 10-second auction deadline is taken from each open round's `ends_at_ms`; `auction_due()` only
  schedules a final decision before the snipe cutoff, while `live.play` separately rejects a bid at
  or after the round deadline. The loop's `wake_in()` caps polling at 200 ms.
- `prepare()` checks interface capacity and switches to the champion rule fallback (the current
  default when registered). Encoder errors during later actions also trigger fallback.
- QUEUED contract state is represented in the shared interface and simulator; the live adapter
  submits contracts through `LiveEngine.sign_contract()`, whose HTTP failure rolls back the local
  provisional contract. I found no direct `live_v6.py` path that silently treats a queued contract
  as active.
- **Finding:** the module docstring says the failing decision is re-done by the fallback. Exceptions
  do trigger an immediate fallback retry, but a decision that merely exceeds its latency budget
  does not: on the second consecutive late result, `_run()` switches the active agent only after the
  primary has already returned that decision. The fallback handles subsequent decisions. Either
  the docstring should be narrowed or that late decision should be re-run if it is still actionable;
  the latter must check the auction deadline before submitting a second bid.
- Patrick's runner result is now available: `runs/results/20261205-2125-patrick-live-v6/status.md`
  reports 13/13 tests passed (10 `test_live_v6`, 3 `test_live`) on a Tesla T4, against source
  commit `3a12a6d`.

## Local run metadata

Result folder: `results/selection-local-2026-12-05/` (50 selection seeds, 20 teams, four lobby
presets, 50 ticks; 2 workers). The harness executes 50 × 4 × number-of-participants games and
records per-team rows with the cash/inventory/refund reconciliation asserted by `breakdown()`.
