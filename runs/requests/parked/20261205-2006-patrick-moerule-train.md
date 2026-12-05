author:   patrick
commit:   main
runtime:  t4
timeout:  60m
priority: critical
commands:
  - python -m unittest bot.training.tests.test_moe_rule -v
  - python -m bot.training.moe_rule.train bench --games 2
  - python -m bot.training.moe_rule.train labels --out /content/moerule --minutes 14 --states 4
  - python -m bot.training.moe_rule.train warm --labels /content/moerule/labels.npz --out /content/moerule
  - python -m bot.training.moe_rule.train rl --init /content/moerule/warm.pt --out /content/moerule --minutes 20 --games 16
collect:
  - /content/moerule/warm.npz
  - /content/moerule/final.npz
  - /content/moerule/metrics.jsonl
  - /content/moerule/labels.npz
why: rule-bot MoE: counterfactual labels, router warm start, PPO fine-tune, numpy export (equivalence checked inside warm/rl); mixed horizons T in 100..1000
