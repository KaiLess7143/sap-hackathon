# Runs on Colab: protocol, journal, order (Patrick, 2026-12-05 21:15 EET)

Every agent reads this before running anything. It replaces any older instruction to run tests or
training on a laptop.

## 1. The rule

- **Laptops write code and analyze results. They do not execute it.** No unit tests, games, probes,
  datagen or training on any laptop, and no package installs for that purpose. This covers all
  three laptops: Patrick's, Jerry's and Kayus's.
- **All execution runs on Colab**, through one central runner on Patrick's laptop (the `colab` CLI,
  Patrick's compute units). Agents request runs; they never open Colab sessions themselves.
- **Exceptions on Jerry's machine:** (1) real-server games: after the candidate MoE has played 50
  simulated games (step R9 below), Jerry runs them on his own GPU machine; (2) the second runner
  (`runner.py --backend local --name jerry-gpu`), which only executes queue requests (no other work).
  The Colab account allows one GPU session at a time, so this second runner adds capacity.

## 2. Runtime choice

**Every run uses a GPU runtime. There are no exceptions** (Patrick, 2026-12-05). That includes
unit tests, games and datagen, so the whole pipeline moves faster.

- **Minimum: 8 GB of GPU memory and 8 GB of system RAM.** T4 (16 GB), L4 (24 GB) and A100 (40 GB)
  all qualify.
- The weight of the loop picks the GPU: take the cheapest that fits (T4 before L4 before A100).
  **Never H100.** Run R2 measures each stage.
- A heavy loop is one where the model step dominates: BC, PPO and MoE league updates. It can
  justify L4 or A100 if R2 shows the T4 is the bottleneck.
- Sim-heavy stages (datagen, tournaments, playouts) are limited by vCPUs. Pick the GPU runtime
  whose vCPU count fits the sim workers, and run the policy forward on the GPU.
- `openspec/COMPUTE.md` records the measurements and the runtime chosen per stage.

## 3. Requesting a run

Push one file to `main`: `runs/requests/<YYYYMMDD-HHMM>-<author>-<slug>.md`.

```
author:   kayus | jerry | patrick
commit:   <sha>        # or main; the runner checks out exactly this
runtime:  t4 | l4 | a100 | auto        # GPU only; auto = the COMPUTE.md choice for this stage
stage:    rN                           # optional; with runtime auto, the COMPUTE.md row looked up (default: the run id)
runner:   colab | jerry-gpu | any          # optional, default any; long PPO runs suit jerry-gpu
timeout:  30m
priority: critical | normal             # critical = on the pipeline path (section 6)
commands:
  - python -m unittest bot.training.tests.test_strategies -v
collect:                                # paths to copy back besides the log
  - openspec/changes/catalog-strategies/results/independence/
why: one line
```

- The runner takes requests in priority order, oldest first, and runs one session at a time.
- It stops each session when the work is done.

## 4. Results

The runner commits `runs/results/<id>/` to `main`:

- `status.md`: state (`queued`, `running`, `passed`, `failed`, `timeout`), commit, runtime, vCPUs,
  wall time and compute units spent.
- `log.txt`: the last 500 lines of output. A failure also keeps the full traceback.
- Test report: pass and fail counts per test module.
- The `collect` paths. Files over 5 MB go to HF `UPBee/spicerush-moe` under `runs/<id>/`, linked
  from `status.md`. `.pt` files never go in git.

The requesting agent reads its results and analyzes them. It writes its findings in its change's
`notes/<author>.md`, then fixes the code and pushes a new request. Agents never rerun anything
locally to check.

## 5. Journal

`runs/JOURNAL.md` on `main` is written by the runner in real time. It is pushed at least every 5
minutes while something runs.

- **One line per event:** `HH:MM EET | <run id> | <event>`. Events are a session start or stop,
  a run start or end, a test failure, a game result (bot, seed, rank, net worth) and compute units
  spent.
- **A batch every 20 games:** a section `## Batch N (games a-b)`, with its images in
  `runs/journal/batch-NNN/`. It covers:
  1. **Leaderboard:** mean and median net worth, mean rank, wins, and games with a store, per bot.
  2. **Charts:** a box plot of net worth per bot, and net worth over ticks for the top 5.
  3. **Map:** zones and stores, with who owned which store and when.
  4. **Strategy profile per bot,** derived from its decisions: store choice, bid behavior (how
     often, how high, auction wins), pricing, supplier mix and contracts.
  5. **Analysis:** two or three lines on what changed and why.
- **Game records:** every game run on Colab writes `games/<run id>/<seed>.json`. It holds the map,
  net worth per tick per team, store ownership, bids, prices, suppliers, contracts and final ranks.
  The journal is built only from these records.
- **Live page:** Patrick also gets a private live page with the same data, updated at each batch.

## 6. Order of runs (critical path)

| Run | What | Code by | Results analyzed by | Runtime |
|---|---|---|---|---|
| R0 | Runner, game-record exporter, journal renderer: smoke run | Patrick | Patrick | t4 |
| R1 | Every unit test on `main` (catalog, interface, tournament, evaluator, experts, MoE), run once on Colab as the baseline | the runner | each owner, for their own modules | t4 |
| R2 | Benchmark: sim workers vs vCPUs, BC/PPO/MoE step speed on T4 vs L4 vs A100; writes `COMPUTE.md` | Patrick | Patrick | t4, l4, a100 |
| R3 | Independence report (`strategy_independence --seeds 0:20`): number of kept strategies = number of experts | Kayus | Kayus | auto |
| R4 | Champion check: `rule:champion` vs the research numbers (287,380 / 182,407 in 20-team fields) | Kayus | Kayus | auto |
| R5 | Expert datagen, BC (imitation of the untuned kept bots), PPO fine-tune per expert | Patrick | Patrick | auto (GPU per R2) |
| R6 | Expert tournament on 3 lobby types plus counterfactual playouts (router labels) | Patrick | Patrick, Jerry | auto |
| R7 | MoE router warm-start on the playout labels | Patrick | Patrick | auto |
| R8 | MoE league training: MoE combinations vs MoEs, old PPO checkpoints (rivals only), rule bots and tuned bots | Patrick | Patrick | auto |
| R9 | Jerry's evaluator: candidate MoE vs best rule bot, unused seeds and held-out styles, 50 games | Jerry | Jerry | auto |
| R10 | Real-server games, at least 3, 10 s auction rounds, after R9 | Jerry | Jerry | Jerry's GPU |
| R11 | Final pick under the selection rule in `PIPELINE.md`; deploy through the live adapter | Patrick, Jerry | Patrick | n/a |

The `tune-strategy-bots` ES runs (Kayus's code) are not on the critical path. They run on a GPU runtime
between critical runs. Tuned bots join R8 as rivals and the final best-rule-bot comparison.

## 7. Who writes what

- **Patrick's laptop (Claude):**
  - Infrastructure: the runner, the game-record exporter, the journal renderer and the live page.
  - Experts code: `V6ExpertBot`, input normalisation, BC and PPO.
  - The tournament and playouts, `train-moe-league`, and the live adapter (`deploy-live-moe` 1.1-1.3).
- **Kayus's laptop:** `catalog-strategies`, the champion comparison script for R4, `tune-strategy-bots`.
  Kayus analyzes R3 and R4.
- **Jerry's laptop:** `evaluate-candidates` (R9), the review of the live adapter, and the
  real-server games (R10) on his GPU.
