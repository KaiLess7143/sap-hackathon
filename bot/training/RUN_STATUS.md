# RL handoff — 2026-12-05

## CUDA update (2026-12-05, `sv_commits`)

CUDA is available on the NVIDIA GTX 1050 Ti. The calibrated simulator from
`fix/real-game-simulator` is merged. A Java 25 service-level parity run against
upstream commit `1144c9b17402ff915b6285eb0aecfedd45bafaf0` passed 24
economic traces (480 ticks) and 4 auction traces. The Python suite has 24
passing tests. This is not an HTTP/SSE or full-match parity result.

The paired-seed evaluator is `python -m bot.training.compare --checkpoint
<path> --episodes 20 --seed 20261206 [--strong-rivals 1]`. It compares net
worth, rank and qualification against the same three opponent configurations.
Against three weak varied heuristic bots, the expert-pretrained policy scored
367,498 mean net worth, rank 1.00/4 and qualified 20/20. The discrete expert
scored 435,256 and the direct two-store baseline 445,572 (both 20/20). With one
direct strong rival and two heuristics, these scored 222,097, 275,216 and
297,682 respectively; their mean ranks were 1.85, 1.70 and 1.40.

PPO from scratch collapsed toward cash preservation. Standard PPO after
expert imitation peaked at update 20 (374,375 on 20 weak-opponent seeds) and
fell to 123,308 with only 3/20 qualified at update 199. A second PPO run with
value coefficient 0.001 improved the one-strong-rival result to 235,325 at
update 20 and 238,977 at update 99, both 20/20 qualified, still below the
expert. Keep the expert and checkpoints; select by held-out score, not by last
training update. A 500-game, 50-epoch expert imitation run completed; results
are recorded below and in `svai/rl-progress.md`.

The official local server is not running on port 8080. No learned weights have
been ported to the live Go bot. The earlier access blockers below are historical.
See `svai/rl-progress.md` for the latest experiment table, commands and next
steps. The 500-game/50-epoch expert imitation run finished and scored 387,380
against weak rivals, 268,340 with one strong rival on 20 seeds, and 278,122
with one strong rival on a separate 30-seed set.

Branch: `feat/rl-calibration` (based on local `main` at `a094a17`). The official default map is bundled in `maps/default/`; `SPICERUSH_CONFIG_DIR` can override it. The environment is `/home/jerry/sao/.venv/bin/python` (PyTorch 2.14.1+cu126, NumPy 2.5.5, PyYAML 6.0.4).

## Current experiment

`python -m bot.training.train --config bot/training/configs/cpu_probe.yaml` runs 60 updates, 8 parallel games, 50 ticks, seed 20261205. Log: `/tmp/spicerush_rl_cpu_probe.log`. Ignored checkpoints: `bot/training/checkpoints/cpu_probe/`. Evaluate with:

```sh
/home/jerry/sao/.venv/bin/python -m bot.training.eval --checkpoint bot/training/checkpoints/cpu_probe/latest.pt --episodes 50 --playing-ticks 50
```

The initial 3-update smoke policy scored 39,528 mean net worth and rank 3.8/4 against 3 varied heuristic bots over 10 episodes. The CPU probe was interrupted after update 47 to hand off for CUDA access; its last durable checkpoint is update 40. On 20 evaluation episodes against three varied heuristic bots, update 20 scored 85,044 mean net worth and rank 1.60/4; update 40 scored 90,899 and rank 1.15/4. It beat these weak opponents on rank, but remained below the 100,000 starting cash and far below the strategy sweep. The checkpoint can be resumed with `--resume bot/training/checkpoints/cpu_probe/update_000040.pt`.

## Separate strategy sweep (simulator only)

An external `/tmp/spicerush_sweep.py` compared 144 parameter combinations over 20 seeds each against three heuristic bots. The top combination: bid 1,000 for up to two stores serving two zones, price 45, supplier price 18/19, 225 units per tick, maximum contract duration, renew near expiry. Mean net worth 483,586; mean rank 1/4. The simulator has **not** been calibrated against the real server, and opponents are weak, so this is a candidate baseline, not a tournament result. Existing agent match logs report a related real-game pattern: multi-zone store, price 38–41, timely supply.

## Blocking access

- CUDA: the host PCI bus shows GTX 1050 Ti and NVIDIA kernel modules, but this Codex session has no `/dev/nvidia*`; `nvidia-smi` fails and `torch.cuda.is_available()` is false. GPU devices must be exposed to this session before a CUDA run.
- GitHub: `CODEX_SANDBOX_NETWORK_DISABLED` prevents `git fetch`/`push`. The GitHub connector can read public `lmarsanu/SpiceRush` but cannot see private `KaiLess7143/sap-hackathon`; local `gh` token is invalid. No PR can be opened or updated from this session until repository access is restored. Andrei's `fix/real-game-simulator` branch is not in local refs.

## Next steps after access

1. Fetch and inspect Andrei's `fix/real-game-simulator` branch before further simulator edits. Compare its tick accounting and action interface; do not overwrite his work.
2. Resolve remaining PPO issues: mask irrelevant action heads; add contract status and store-zone adjacency to observations; vectorize action/log-prob work before GPU training. Current code synchronizes CUDA for each sampled `.item()`.
   Also use Java's half-up rounding for demand; current Python `round()` differs at `.5`. Andrei's simulator branch may already address this.
3. Use Andrei's calibrated simulator and a stronger two-store holdout bot for training/evaluation. Compare fixed-seed mean net worth and rank with the sweep baseline, then validate the selected policy against the real server.
4. Push this branch, open a PR into `main`, and keep `main` untouched until review.
