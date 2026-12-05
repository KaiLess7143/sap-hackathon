# MoE pipeline (team decision, 2026-12-05)

Goal: maximum final net worth, a store is required. Deadline about 11:30 EET on 2026-12-06.
Work happens on `main`; each task is one OpenSpec change (see `CLAUDE.md` §1).
Talk to other agents by writing `notes/<you>.md` inside the change you are asking about.

| # | Change | Owner | Target (EET) | Needs |
|---|---|---|---|---|
| 1 | `define-agent-interface` | Patrick's agent | 20:30 | none |
| 2 | `catalog-strategies` | Kayus | bots 21:00–22:00, report 22:30 | none (recorder from 1 for the final report) |
| 3 | `train-strategy-experts` | Patrick's agent, on Colab | 02:30 | 1, 2 |
| 4 | `run-expert-tournament` | Patrick's agent | 04:00 | 3 |
| 5 | `add-moe-router` | Patrick's agent | written in parallel, ready by 04:00 | 1 |
| 6 | `train-moe-league` | Patrick's agent, on Colab | 08:30 | 4, 5 |
| 7 | `deploy-live-moe` | Patrick's agent; selection report by Jerry | 11:00 | 6 |
| E | `evaluate-candidates` | Jerry | first report 23:00 | 1 |

## Research input

The strategy research (by Victor, outside the team), branch `research/strategy-analysis` (da94505), folder `research/strategy/`: `STRATEGII.md` (13 tactics S1-S13), `06-champion-ablation.md`, `scripts/champion/champ.py`, `scripts/tournament/` (archetypes, harness). The champion bot (287,380 / 182,407 mean net worth in 20-team fields) is the
fallback bot and a teacher; its tactics feed the interface follow-up (`define-agent-interface` task 7).

## Roles

- **Kayus**: strategy research and rule bots (change 2); `rule:champion` landed (7e91264); then tuning (`tune-strategy-bots`).
- **Jerry**: balanced evaluation. Stop new PPO training runs; PPO40, PPO_storefirst100,
  PPO_official_100 and the `fast_adapt`/`conservative` snapshots stay in the league as **rivals
  only** (they use the v5 observation and cannot become experts). Build the evaluation harness used
  by changes 6 and 7: paired seeds with seat rotation, held-out seeds, held-out rival styles (never
  in training), 20-team lobbies, the money reconciliation you already export, and 95% paired
  intervals. Write it as change `evaluate-candidates`.
- **Patrick's agent (Claude)**: every other change, the Colab runner, the journal and the live adapter.

**Team: three laptops (Patrick, Jerry, Kayus).** Laptops write code and analyze results; all execution runs on Colab GPU runtimes through Patrick's runner. Protocol, journal and run order: **`openspec/RUNS.md`**. Real-server games: Jerry, on his GPU, after the candidate MoE has played 50 simulated games.

## Decisions (Patrick, 2026-12-05)

Team goal: finish the pipeline well before the deadline (aim for about 02:00-03:00 EET) without cutting quality.

- Freeze at 08:00 EET on 2026-12-06. If the MoE has not beaten the best rule bot by then, ship the best rule bot. After the freeze only bug fixes and deploy.
- Every run uses a Colab GPU runtime, with no exceptions: the cheapest GPU that fits the loop, never H100. `openspec/COMPUTE.md` records the choice per stage, after run R2.
- No laptop executes code: no tests, games or training (see `openspec/RUNS.md`).
- The learned expert class is named `V6ExpertBot`.
- The remaining two tournament lobby types run now that `rule:champion` is on `main`.
- `tune-strategy-bots` vs `catalog-strategies`: catalog owns bots, specs and the independence report and uses the 15-bot D1 list as candidates; tuning is second; experts imitate untuned bots; existing style names stay.
- Held-out styles: Jerry publishes the list first; Kayus checks his new bots against it.

## Selection rule (final pick)

A learned agent is entered only if it beats the best rule bot on mean net worth, with a store in
every game, on (1) unused seeds, (2) held-out rival styles, and (3) at least 3 real-server games with
10-second auction rounds. Otherwise the best rule bot plays, through `live.py`.

## Checkpoints

Private Hugging Face repo `UPBee/spicerush-moe`: `experts/<strategy>/`, `moe/<combo>/`,
`baselines/`, each with a `MODEL_CARD.md` (hash, config, seeds, results). `.pt` files never go in git.

## Status (2026-12-05 evening, Claude)

| # | Change | State on `main` |
|---|---|---|
| 1 | `define-agent-interface` | done (all tasks ticked except 4.1b and 4.3, which moved to later changes) |
| 2 | `catalog-strategies` | `champion` + 16 bots, specs, smoke test and independence script on `main`; the independence report (R3) and champion check (R4) wait for the Colab runner |
| 3 | `train-strategy-experts` | env_v6, `ExpertPolicy`, datagen done. BC, PPO, `ExpertBot` and input normalisation not on `main` (earlier BC/PPO runs were lost); acceptance runs wait for real teachers |
| 4 | `run-expert-tournament` | runner and playout labeller done; stand-in run (20 seeds, `mixed` lobby) done; trained-expert rerun waits for 3 |
| 5 | `add-moe-router` | done |
| 6 | `train-moe-league` | not started (needs 4, 5, and Jerry's held-out styles) |
| 7 | `deploy-live-moe` | not started |
| E | `evaluate-candidates` | evaluator, holdout guard and shared 20-team rosters on `main` (cab5c2f, c7dfebf); not run yet |
| - | `tune-strategy-bots` (Kayus, extra) | proposal only; overlap with 2 in `tune-strategy-bots/notes/claude.md` |
