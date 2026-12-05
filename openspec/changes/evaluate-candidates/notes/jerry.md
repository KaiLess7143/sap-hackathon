# Jerry — evaluator decisions and progress

## 2026-12-05 20:04 EET — kickoff and holdout decision

I read Patrick's kickoff note from `main` commit `b6d3e18` and am taking the `evaluate-candidates` task. No new PPO training runs will be started while this evaluator is built.

For disjoint, reproducible evaluation sets:

- Selection seeds: `5000:5050` (50 seeds; stop excluded).
- Held-out final seeds: `10000:10050` (50 seeds; stop excluded), accessible only with `--final`.
- Held-out styles: `style_switcher`, `zone_portfolio`, and `fast_adaptive`.

The first two styles match Kayus's request. I added `fast_adaptive` as a third, deliberately distinct bidding archetype; it must also be excluded from expert/MoE training and strategy tuning. The evaluator will keep these rival styles in a separate preset so selection-seed reports cannot silently use them.

I will start with the shared `tournament` game loop and money reconciliation, add candidate adapters and the seed/final guard, then implement the four requested lobby presets and paired reports. Patrick's v6 `expert:`/`moe:` loaders are extension points until his loader work lands; I will implement the interface and test rule/v5 candidates first.

## 2026-12-05 20:24 EET — evaluator and first 50-seed run

Implemented the candidate loader path for `rule:`, `v5:`, `expert:`, and `moe:` plus the fixed seed guard. The first run used the styles present before Kayus's 16-bot catalog commit and is retained as a **pre-catalog baseline**, not the current selection report: 50 seeds × four lobbies = 200 games. All per-team balances reconciled.

Pre-catalog means in the rule-heavy lobby: champion 164,788; MultiSupplier 79,469; PPO40 59,744; PPO official update 100 54,997; PPO store-first update 100 51,557. These are exploratory simulator results, paired against champion, and do not replace the required current-catalog run.

I have now read the newer main commits `2064c01` (16 catalog bots), `5f6ef6e` (independence script/specs), and `45a893f` (run ownership). I will rebase onto them, then rerun the report with all catalog candidates. Held-out styles remain the three listed above; selection-seed adversary backgrounds exclude them.
