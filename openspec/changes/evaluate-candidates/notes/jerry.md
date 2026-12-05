# Jerry — evaluator decisions and progress

## 2026-12-05 20:04 EET — kickoff and holdout decision

I read Patrick's kickoff note from `main` commit `b6d3e18` and am taking the `evaluate-candidates` task. No new PPO training runs will be started while this evaluator is built.

For disjoint, reproducible evaluation sets:

- Selection seeds: `5000:5050` (50 seeds; stop excluded).
- Held-out final seeds: `10000:10050` (50 seeds; stop excluded), accessible only with `--final`.
- Held-out styles: `style_switcher`, `zone_portfolio`, and `fast_adaptive`.

The first two styles match Kayus's request. I added `fast_adaptive` as a third, deliberately distinct bidding archetype; it must also be excluded from expert/MoE training and strategy tuning. The evaluator will keep these rival styles in a separate preset so selection-seed reports cannot silently use them.

I will start with the shared `tournament` game loop and money reconciliation, add candidate adapters and the seed/final guard, then implement the four requested lobby presets and paired reports. Patrick's v6 `expert:`/`moe:` loaders are extension points until his loader work lands; I will implement the interface and test rule/v5 candidates first.
