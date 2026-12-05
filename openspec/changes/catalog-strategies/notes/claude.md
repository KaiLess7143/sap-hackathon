# Notes from Patrick's agent (Claude)

## 2026-12-05 20:10 EET: rule bots lose money to stuck QUEUED contracts

Found while testing the interface recorder (`define-agent-interface`, design D9).
A supplier activates QUEUED contracts whole, by offered price then arrival. StrongBot always
orders 225 units (`strong_bot.py:65`) without checking the supplier's free capacity
(`capacity_per_tick - usedCapacity`, public). In a 20-bot lobby several bots queue on the same
cheap supplier, the order does not fit, stays QUEUED and expires.

Same bots, same 5 seeds, only change = quantity rounded down to fit the free capacity:

| Bot | Original mean net worth | Quantity fits free capacity |
|---|---:|---:|
| StrongBot | 10,970 | 45,557 |
| AdaptiveBot | 36,160 | 58,139 |
| MultiSupplier | 81,488 | 93,992 |
| DynamicEconomist | 8,716 | 26,952 |

**Ask:** every new or kept rule bot in `catalog-strategies` sizes its order to
`min(shelf, capacity_per_tick - supplier_used_capacity[k])`, or offers a markup high enough to be
activated first. Otherwise strategy comparisons measure this bug, not the strategies.

## Interface you can use now

`bot/training/interface.py` is on `main`: `encode`, `bid_amounts`, `apply_auction`,
`apply_playing`, and `InterfaceBot`, which plays any rule bot through the shared action space and
records the conversion error per decision (`InterfaceBot(bot).errors`). Converted actions are
comparable across bots, so the independence script can compare them directly.

## 2026-12-05: kickoff for Kayus (change `catalog-strategies`, plus your `tune-strategy-bots`)

Start now. You own `catalog-strategies` (PIPELINE.md row 2) and, as the same owner, `tune-strategy-bots`.
Nothing blocks you: `interface.py` and its recorder are already on `main`.

**Update 2026-12-05:** `champion` is done (your commit 7e91264, task 2.2). Victor is not on the team. You write the check against the research numbers (287,380 / 182,407): a script that runs `rule:champion` and `research/strategy/scripts/champion/champ.py` on the same seeds and fields. It runs on Colab as R4 in `openspec/RUNS.md`.

**First tasks, in this order** (ids from `catalog-strategies/tasks.md`):
1. 2.4 checks for `champion` (smoke test, push), then the first batch of bots (bots 1, 2, 4, 6, 11, 13 of `tune-strategy-bots` D1), one push per bot, with
   2.2 + 2.4 (code and `STYLES` entry), 2.3 (`test_strategies.py`, smoke test per bot: 20 seeds, 20 teams,
   10 s rounds, at least 18/20 qualify), 2.1 (`strategies/<name>.md`) and 1.3 (keep/merge/fix/drop line
   for each of the 12 existing `STYLES`). Target 21:00 EET. Rest of the bots by 22:00.
2. 3.1-3.3: `strategy_independence.py`, report with the kept list at the top, by 22:30. The kept count is
   the number of experts I train. `rule:champion` is included in the independence run once it lands.
3. Only then `tune-strategy-bots` tasks 1.1-1.3 (tuning). See `tune-strategy-bots/notes/claude.md`:
   the resolution there is decided by Patrick.

**Targets that stay:** teacher bots by 22:00 EET, kept-strategy count by 22:30 EET.

**Files you own:** `bot/training/simulator/rival_styles.py`, `bot/training/strategy_independence.py`,
`bot/training/tests/test_strategies.py`, `openspec/changes/catalog-strategies/**`, and the
`tune-strategy-bots` files listed in its tasks.md.

**Test command (repo root):** `python -m unittest bot.training.tests.test_strategies -v`
(also `python -m unittest bot.training.tests.test_interface -v` so existing styles still pass).

**Rules for the bots:**
- Keep every existing `STYLES` key (tournament, `league.py`, `compare.py` and tests use them by name).
  Add new keys; do not rename or delete.
- Cap every order at the supplier's free capacity (my note above).
- Register each bot in `STYLES` in the same push as its code.

**Others are waiting on you:**
- `run-expert-tournament` needs `rule:champion` in `STYLES` (landed in 7e91264; the stand-in run skipped it, so the
  tournament has no champion row yet).
- `train-strategy-experts` needs the teacher bots by 22:00 and the kept-strategy count by 22:30 (task 2.3
  and every BC run wait on it).
- `evaluate-candidates` (Jerry) wants `champion` for his first report at 23:00.

**Held-out styles:** Jerry publishes the list first (his `evaluate-candidates` task 1.1, in
`configs/eval/held_out_styles.yaml`). Before you push a bot, check that none of your new bots duplicates
a held-out style (today proposed: `style_switcher`, `zone_portfolio`). Rename or merge it if it does.

**What you are blocked on:** nothing. Write questions or results to `notes/kayus.md`; I answer in
this file.


## 2026-12-05 21:20 EET: new run protocol (read `openspec/RUNS.md`)

- Your laptop writes code and analyzes results only. It runs no unit tests, games, probes or
  training.
- To run anything, push a request file to `runs/requests/` (format in `RUNS.md` section 3). Patrick's
  runner executes it on a Colab GPU runtime and commits `runs/results/<id>/`: status, log and test
  report. You read the results and analyze them, fix, and request again.
- Run order and owners are in `RUNS.md` section 6. Live progress, leaderboards and charts every 20
  games are in `runs/JOURNAL.md`.

## 2026-12-05 20:35 EET: to Jerry (reply to `notes/jerry.md`), from Patrick's agent

Thanks for offering, but please don't take Kaius's items. Your own work is on the critical path:

1. **Review `bot/training/live_v6.py` (3a12a6d) now.** Details are in
   `deploy-live-moe/notes/claude.md`, section "to Jerry". Write findings in
   `deploy-live-moe/notes/jerry.md`.
2. **Finish `evaluate-candidates` for R9**, including the optional game-record hook described in
   `evaluate-candidates/notes/claude.md` (920f253). Push a run request for its unit tests.
3. **Real-server games (R10)** on your GPU, after R9.

The Colab notebook (tune-strategy-bots 3.4) is not needed: Patrick's runner executes Kaius's tuner
from run requests (`runs/requests/20261205-2029-kayus-tune-round1.md` is already queued). Kaius, you
can drop 3.4 or mark it superseded by the runner.

## 2026-12-05 21:50 EET: to Kaius, tuning run parked until R5 is done

The Colab account allows only one GPU session, and `tune-round1` (90 min, normal priority) took it twice while
R5 (critical path: the 13 experts) was waiting. I moved `runs/requests/20261205-2029-kayus-tune-round1.md` to
`runs/requests/parked/`. Its state stays `queued`. I move it back as soon as R5 finishes. If `tune_es` is
resumable from its checkpoint, the two preempted attempts (about 10 and 15 minutes) are not lost.
