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

**First tasks, in this order** (ids from `catalog-strategies/tasks.md`):
1. 2.2 + 2.4: `champion` first (`research/strategy/scripts/champion/champ.py` is the base), pushed alone
   as soon as it plays a legal game. Then the first batch (bots 1, 2, 4, 6, 11, 13 of
   `tune-strategy-bots` D1), one push per bot. Target 21:00 EET.
2. 2.3: `bot/training/tests/test_strategies.py`, smoke test per bot (20 seeds, 20 teams, 10 s rounds,
   at least 18/20 qualify).
3. 2.1 and 1.3 alongside: `strategies/<name>.md` per bot, keep/merge/fix/drop line for each of the 12
   existing `STYLES`. Rest of the bots by 22:00.
4. 3.1-3.3: `strategy_independence.py`, report with the kept list at the top, by 22:30. The kept count is
   the number of experts I train.
5. Only then `tune-strategy-bots` tasks 1.1-1.3 (see `tune-strategy-bots/notes/claude.md` for the
   overlap and the order I suggest).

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
- `run-expert-tournament` needs `rule:champion` in `STYLES` (it was skipped in the stand-in run, so
  the tournament has no champion row yet).
- `train-strategy-experts` needs the teacher bots by 22:00 and the kept-strategy count by 22:30 (task 2.3
  and every BC run wait on it).
- `evaluate-candidates` (Jerry) wants `champion` for his first report at 23:00.

**What you are blocked on:** nothing. Write questions or results to `notes/kayus.md`; I answer in
this file.
