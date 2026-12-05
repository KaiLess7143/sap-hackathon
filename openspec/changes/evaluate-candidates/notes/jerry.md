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
