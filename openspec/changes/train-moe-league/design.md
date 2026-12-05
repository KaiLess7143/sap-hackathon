## Decisions

**D1. Where.** Rollouts on local CPU cores (batched MoE inference, 20 seats); gradient steps local or
on a Colab T4 (1.32 units/h) depending on measured speed; H100/A100 not needed.

**D2. Synthetic rival memory.** Each simulated rival gets a fake teamName and stats sampled from its
style's recorded games, so the cross-game features are not all "new" in training.

**D3. Time budget.** Phase 1 about 1 h per combination, phase 2 about 2 h, three combinations run in
parallel processes.
