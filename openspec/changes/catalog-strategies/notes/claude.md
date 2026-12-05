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

**Update 2026-12-05 (decided by Patrick): `champion` is now Victor's** (see "To Victor" below). Do not write it.

**First tasks, in this order** (ids from `catalog-strategies/tasks.md`):
1. First batch of bots (bots 1, 2, 4, 6, 11, 13 of `tune-strategy-bots` D1), one push per bot, with
   2.2 + 2.4 (code and `STYLES` entry), 2.3 (`test_strategies.py`, smoke test per bot: 20 seeds, 20 teams,
   10 s rounds, at least 18/20 qualify), 2.1 (`strategies/<name>.md`) and 1.3 (keep/merge/fix/drop line
   for each of the 12 existing `STYLES`). Target 21:00 EET. Rest of the bots by 22:00.
2. 3.1-3.3: `strategy_independence.py`, report with the kept list at the top, by 22:30. The kept count is
   the number of experts I train. `rule:champion` (Victor) is included in the independence run once it lands.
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
- `run-expert-tournament` needs `rule:champion` in `STYLES` (Victor, not you; it was skipped in the
  stand-in run, so the tournament has no champion row yet).
- `train-strategy-experts` needs the teacher bots by 22:00 and the kept-strategy count by 22:30 (task 2.3
  and every BC run wait on it).
- `evaluate-candidates` (Jerry) wants `champion` (Victor) for his first report at 23:00.

**Held-out styles:** Jerry publishes the list first (his `evaluate-candidates` task 1.1, in
`configs/eval/held_out_styles.yaml`). Before you push a bot, check that none of your new bots duplicates
a held-out style (today proposed: `style_switcher`, `zone_portfolio`). Rename or merge it if it does.

**What you are blocked on:** nothing. Write questions or results to `notes/kayus.md`; I answer in
this file.

## 2026-12-05: To Victor (change `catalog-strategies`, champion part)

Start now. You wrote the research on branch `research/strategy-analysis` (da94505), including
`research/strategy/scripts/champion/champ.py`. Decided by Patrick: you port the champion bot into the
repo as `rule:champion`. This is `catalog-strategies` tasks 2.2 and 2.4, champion parts only. Kayus does
every other bot, so you two do not touch the same bot. After this you take `deploy-live-moe` task 1.4
(real-server games and selection report input); that starts after change 6, so do not wait for it now.

**What to port:** `champ.py` (287,380 / 182,407 mean net worth in 20-team fields) as a bot class in
`bot/training/simulator/rival_styles.py`, registered as `STYLES["rule:champion"]` in the same push
(`STYLES` is defined near line 649; follow how the existing entries are built). Rules:
- Keep every existing `STYLES` key; only add. Do not rename or delete.
- Cap every order at `min(shelf, capacity_per_tick - supplier_used_capacity[k])`, or offer a markup
  high enough to be activated first (the stuck-QUEUED note at the top of this file).
- The bot must act through the same state the simulator gives rival bots; no access to hidden state.
- Push alone as soon as it plays a legal game, then tune nothing further.

**Files you touch:** `bot/training/simulator/rival_styles.py` (champion class and its `STYLES` entry only),
and `openspec/changes/catalog-strategies/strategies/champion.md` (D2 template, task 2.1 for champion).
Kayus edits the same `rival_styles.py`: `git pull --rebase origin main` before each push, small commits.

**Tests (repo root):** `bot/training/tests/test_strategies.py` does not exist yet. Kayus creates it
(task 2.3) in his first batch. Until it lands, run
`python -m unittest bot.training.tests.test_interface -v` (it builds games from `STYLES`) and the tournament
runner on champion, for example
`python -m bot.training.tournament.run --participants rule:champion --seeds 0:20 --out <dir>`
(check `--help`; flags are `--participants`, `--lobby`, `--seeds`, `--out`, `--workers`).
When `test_strategies.py` lands, run `python -m unittest bot.training.tests.test_strategies -v` and
make sure `rule:champion` is in its list (add the line if Kayus's test does not pick up `STYLES` keys
automatically). At least 18/20 seeds must qualify with no exceptions or rejected actions.

**Done =** `rule:champion` is in `STYLES` on `main` and playable by the tournament runner
(`bot/training/tournament/`) in a 20-team lobby, smoke test green. **Target 21:30 EET.**

**Others waiting on you:** `run-expert-tournament` (champion row; the remaining two lobby types run after
`rule:champion` lands), `train-strategy-experts` (champion teacher), `evaluate-candidates` (Jerry, first
report 23:00). Questions: write `notes/victor.md` in this folder; I answer in this file.
