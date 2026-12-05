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

## Roles

- **Kayus**: strategy research and rule bots (change 2).
- **Jerry**: balanced evaluation. Stop new PPO training runs; PPO40, PPO_storefirst100,
  PPO_official_100 and the `fast_adapt`/`conservative` snapshots stay in the league as **rivals
  only** (they use the v5 observation and cannot become experts). Build the evaluation harness used
  by changes 6 and 7: paired seeds with seat rotation, held-out seeds, held-out rival styles (never
  in training), 20-team lobbies, the money reconciliation you already export, and 95% paired
  intervals. Write it as change `evaluate-candidates`.
- **Patrick's agent (Claude)**: every other change, and all Colab runs.

## Selection rule (final pick)

A learned agent is entered only if it beats the best rule bot on mean net worth, with a store in
every game, on (1) unused seeds, (2) held-out rival styles, and (3) at least 3 real-server games with
10-second auction rounds. Otherwise the best rule bot plays, through `live.py`.

## Checkpoints

Private Hugging Face repo `UPBee/spicerush-moe`: `experts/<strategy>/`, `moe/<combo>/`,
`baselines/`, each with a `MODEL_CARD.md` (hash, config, seeds, results). `.pt` files never go in git.
