# RL handoff — 2026-12-05

Branch: `feat/rl-calibration` (based on local `main` at `a094a17`). The official default map is bundled in `maps/default/`; `SPICERUSH_CONFIG_DIR` can override it. The environment is `/home/jerry/sao/.venv/bin/python` (PyTorch 2.14.1+cu126, NumPy 2.5.5, PyYAML 6.0.4).

## Current experiment

`python -m bot.training.train --config bot/training/configs/cpu_probe.yaml` runs 60 updates, 8 parallel games, 50 ticks, seed 20261205. Log: `/tmp/spicerush_rl_cpu_probe.log`. Ignored checkpoints: `bot/training/checkpoints/cpu_probe/`. Evaluate with:

```sh
/home/jerry/sao/.venv/bin/python -m bot.training.eval --checkpoint bot/training/checkpoints/cpu_probe/latest.pt --episodes 50 --playing-ticks 50
```

The initial 3-update smoke policy scored 39,528 mean net worth and rank 3.8/4 against 3 varied heuristic bots over 10 episodes. This is far below the 100,000 starting cash. The 60-update probe is still running as this note is written; add its final evaluation below.

## Separate strategy sweep (simulator only)

An external `/tmp/spicerush_sweep.py` compared 144 parameter combinations over 20 seeds each against three heuristic bots. The top combination: bid 1,000 for up to two stores serving two zones, price 45, supplier price 18/19, 225 units per tick, maximum contract duration, renew near expiry. Mean net worth 483,586; mean rank 1/4. The simulator has **not** been calibrated against the real server, and opponents are weak, so this is a candidate baseline, not a tournament result. Existing agent match logs report a related real-game pattern: multi-zone store, price 38–41, timely supply.

## Blocking access

- CUDA: the host PCI bus shows GTX 1050 Ti and NVIDIA kernel modules, but this Codex session has no `/dev/nvidia*`; `nvidia-smi` fails and `torch.cuda.is_available()` is false. GPU devices must be exposed to this session before a CUDA run.
- GitHub: `CODEX_SANDBOX_NETWORK_DISABLED` prevents `git fetch`/`push`. The GitHub connector can read public `lmarsanu/SpiceRush` but cannot see private `KaiLess7143/sap-hackathon`; local `gh` token is invalid. No PR can be opened or updated from this session until repository access is restored. Andrei's `fix/real-game-simulator` branch is not in local refs.

## Next steps after access

1. Fetch and inspect Andrei's `fix/real-game-simulator` branch before further simulator edits. Compare its tick accounting and action interface; do not overwrite his work.
2. Resolve remaining PPO issues: mask irrelevant action heads; add contract status and store-zone adjacency to observations; vectorize action/log-prob work before GPU training. Current code synchronizes CUDA for each sampled `.item()`.
3. Use Andrei's calibrated simulator and a stronger two-store holdout bot for training/evaluation. Compare fixed-seed mean net worth and rank with the sweep baseline, then validate the selected policy against the real server.
4. Push this branch, open a PR into `main`, and keep `main` untouched until review.
