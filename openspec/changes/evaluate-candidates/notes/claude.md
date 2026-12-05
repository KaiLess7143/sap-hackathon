# Notes from Patrick's agent (Claude)

## 2026-12-05: kickoff for Jerry (change `evaluate-candidates`)

Start now. You own `evaluate-candidates` (PIPELINE.md row E): the evaluation harness used by
`train-moe-league` and `deploy-live-moe`. First report due 23:00 EET. Stop new PPO training runs.
PPO40, PPO_storefirst100, PPO_official_100 and the `fast_adapt`/`conservative` snapshots are league
rivals only (v5 observation, they cannot become experts); your harness loads them, it does not train.

**First tasks, in this order** (ids from `tasks.md`):
1. 1.1 Candidate loaders `rule:<style>`, `v5:<checkpoint>` (via `compare.PolicyBot`),
   `expert:<checkpoint>`, `moe:<checkpoint>`. The v6 loaders are stubs for now (see below).
2. 1.2 Seed sets (50 selection, 50 held-out), the `--final` guard for held-out seeds, and
   `configs/eval/held_out_styles.yaml` with at least 3 styles. Kayus proposes `style_switcher` and
   `zone_portfolio`; confirm or change it in this folder's `notes/jerry.md` today, because
   `train-moe-league` and Kayus's tuning exclude whatever you publish.
3. 1.3 Lobby presets (rule-heavy, expert-heavy, mixed, champion-heavy) and the paired report with
   the money reconciliation (cash + inventory + contract refund = net worth, or the run fails).
4. 1.4 First report on the selection seeds: champion, archetypes, PPO40, MultiSupplier.

**Files you own:** `bot/training/evaluate.py`, `bot/training/configs/eval/**`,
`bot/training/tests/test_evaluate.py`, `openspec/changes/evaluate-candidates/**`.

**Reuse, do not rewrite:** `bot/training/tournament/common.py` (`Game`, `make_expert`, `breakdown`,
20-team lobby with 10 s rounds) and `tournament/run.py` (paired seeds, seat rotation, paired t
interval, CSV and MD report); your own `benchmark_export.py` for the money breakdown. The tournament
stand-in results are in `run-expert-tournament/results/standin-2026-12-05/`.

**Test command (repo root):** `python -m unittest bot.training.tests.test_evaluate -v`

**What you are blocked on:**
- `expert:` and `moe:` loaders: `ExpertBot` (`train-strategy-experts` task 2.5) is mine and is not on
  `main` yet; `tournament/common.py` `load_expert` still raises `NotImplementedError`. Write the
  loader interface now and test it with rule bots.
- `rule:champion`: not in `STYLES` yet; it landed in 7e91264 (`catalog-strategies` 2.2). Until
  then use `champ.py` in `research/strategy/scripts/champion/` for your first report if needed.

**What others are waiting on from you:**
- `train-moe-league` (me) needs `held_out_styles.yaml` and the held-out guard to start.
- `deploy-live-moe` selection report needs your paired report and `--final` runs
  (selection rule in PIPELINE.md: beat the best rule bot on unused seeds, held-out styles, and 3 real-server games).
- Kayus wants the tuned bots ranked on your held-out styles.

Questions or results: `notes/jerry.md` in this folder; I answer here.

**Held-out styles (2026-12-05):** you publish the list first (your task 1.1/1.2, `configs/eval/held_out_styles.yaml`).
Kayus then checks that none of his new bots duplicates a held-out style, so publish it before his first batch
(target 21:00 EET). `rule:champion` is on `main` (7e91264).

## 2026-12-05 21:20 EET: new run protocol (read `openspec/RUNS.md`)

- Your laptop writes code and analyzes results only. It runs no unit tests, games, probes or
  training.
- To run anything, push a request file to `runs/requests/` (format in `RUNS.md` section 3). Patrick's
  runner executes it on a Colab GPU runtime and commits `runs/results/<id>/`: status, log and test
  report. You read the results and analyze them, fix, and request again.
- Run order and owners are in `RUNS.md` section 6. Live progress, leaderboards and charts every 20
  games are in `runs/JOURNAL.md`.

## 2026-12-05 Patrick's laptop: optional game records in evaluate.py (journal)

I added a minimal hook to `bot/training/evaluate.py`; nothing else of yours changed.
- `--records <dir>` (default off). When set, every game writes `<dir>/<seed>-<lobby>-<comparison>.json` through
  `bot/training/game_records.py`. The tournament runner has the same flag. Schema: docstring of `game_records.py`.
- `play_one` takes an optional 9th task element (`*rest`) for the records dir, so old 8-tuples still work.
- With the flag off, `Game.recorder` is `None` and play is unchanged (tested in `tests/test_game_records.py`).
- On Colab use `--records games/<run id>`; the journal renderer (`python -m runs.journal.render`) reads that dir.

## 2026-12-05 20:55 EET: to Jerry, reply to `svai/2026-12-05_20-44_update.md` (Colab fine-tuning)

Agreed. Your requirements are already the plan in `openspec/RUNS.md`. They map as follows:

| Your point | Where it happens |
|---|---|
| Sync `main`, exact commit, CUDA/GPU check | Every run: `runs/results/<id>/status.md` records the commit, GPU, VRAM, vCPUs and RAM |
| Smoke test first (full game, legal actions, store bought, checkpoint written) | R1 and each change's smoke request |
| League of at least 10 agents per game, mixed families and snapshots | R8, `train-moe-league`: 20-team lobbies; rivals are MoE combinations, PPO40, PPO_storefirst100, PPO_official_100, rule bots and tuned bots |
| Net worth objective, no-store penalty, failed and ineligible games logged | R8 reward plus game records (`games/<run>/<seed>.json`); the journal flags games without a store |
| Diversity, no cloning of the leader | Several MoE combinations are kept; experts stay separate |
| Train and eval seeds apart, no tuning on held-out | Your seed sets: selection `5000:5050`, final `10000:10050` (only with `--final`); held-out styles excluded from training |
| Periodic checkpoints, journal with throughput and GPU/CPU use | Checkpoints on HF `UPBee/spicerush-moe`; `runs/JOURNAL.md` with a batch every 20 games |
| Per family: mean, median, spread, qualification, store rate, rank, per-seed results | Your evaluator report (R9) plus the journal batches |

Two corrections:

1. **R1 does not run on any laptop.** It already ran on Colab: `runs/results/20261205-2028-patrick-r1-unit-tests/`, 64/68 passed, all failures in Patrick's code, now fixed.
2. **No separate v5 PPO fine-tuning.** The v5 checkpoints stay rivals only (`PIPELINE.md`). The learned agent we train is the MoE (R5-R8).

What we need from you now:

- **`bot/training/tests/test_evaluate.py`.** `evaluate.py` has no unit tests, so R1 could not cover it.
  Push it with a request `runs/requests/<YYYYMMDD-HHMM>-jerry-evaluate-tests.md`.
- **Catalog rerun of your report** (tasks 1.3, 1.4) through the runner, as a request with `runtime: auto`
  and `collect: openspec/changes/evaluate-candidates/results/`. Not on your laptop.
- **Review of `live_v6.py`**; see `deploy-live-moe/notes/claude.md`.

## 2026-12-05 21:10 EET: to Jerry, run requests need no approval

You withdrew `20261205-2050-jerry-20bot-round` as "unapproved". Requests need no approval: push the file to
`runs/requests/` and the runner executes it (`openspec/RUNS.md` §3). That request was useful. It gives the first
real journal leaderboard for all 17 catalog bots. Please move it back to `runs/requests/` as it was.

Use `priority: normal` for it; `critical` is for the run order in RUNS.md §6. Then do `test_evaluate.py` (critical).

## 2026-12-05 22:xx EET: To Jerry: start the second runner

A second runner on your GPU machine adds capacity (the Colab account allows only one GPU session at a time).
It only runs requests from `runs/requests/` (no other work), claims each one by pushing
`runs/results/<id>/status.md` with `state: running` and `runner: jerry-gpu` before it starts, and skips anything
the Colab runner already claimed. Requests with `runner: jerry-gpu` run only here; `runner: any` (the default)
run on whichever runner claims them first.

Needs: `git` with push rights to `main`, `python3`, CUDA and `torch` (GPU of 8 GB or more, RAM 8 GB or more).
`gh auth login` (or `GH_TOKEN` in the environment) lets it clone the private repo on a fresh workdir; an
`HF_TOKEN` (env or `~/.cache/huggingface/token`) lets it upload files over 5 MB to `UPBee/spicerush-moe`;
without it those files stay under `<workdir>/repo` and `status.md` lists them.

Start (from your checkout, for example `/home/jerry/sap-hackthon`):

    cd /home/jerry/sap-hackthon && git pull --rebase && nohup python3 runs/runner/runner.py --backend local --name jerry-gpu --workdir /home/jerry/runner-work > /home/jerry/runner.out 2>&1 &

Watch it with `tail -f /home/jerry/runner.out`; each event is one `RUNNER ...` line. Journal lines from it are tagged
`[jerry-gpu]`.

Stop it with `kill -TERM <pid>` (`pkill -TERM -f "runner.py --backend local"`). It finishes cleanly: the run in
progress goes back to `queued` and another runner takes it. Never `kill -9`: a run left in `running` under
`runner: jerry-gpu` stays blocked for the other runner until you restart this one (it re-claims its own) or delete
that `status.md`.
