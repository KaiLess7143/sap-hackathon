Owner: Patrick's agent (code by Sonnet subagents). Files: `bot/training/env_v6.py`,
`bot/training/experts/**`, `bot/training/configs/experts/**`, `bot/training/tests/test_experts.py`.

## 1. Environment and policy
- [ ] 1.1 `env_v6.py`: learner seat via `interface.py`, roster config, D5 auction timing, reward and no-store penalty
- [ ] 1.2 `experts/policy.py`: `ExpertPolicy` (flat + slot one-hot, heads per `interface.HEADS`, value head), masked sampling and log-probs

## 2. Data and BC
- [ ] 2.1 `experts/datagen.py`: multiprocessing games, `InterfaceBot` recording, shards (`.pt`) with seeds
- [ ] 2.2 `experts/bc.py`: masked CE training, held-out accuracy per head, checkpoint via `v6_payload`
- [ ] 2.3 Acceptance run: BC expert vs teacher, 50 paired seeds

## 3. PPO with KL
- [ ] 3.1 `experts/ppo_kl.py`: PPO on `env_v6`, KL to frozen BC expert, per-phase advantage normalization
- [ ] 3.2 Acceptance run: fine-tuned vs BC, 50 paired seeds; agreement matrix vs all teachers

## 4. Publish
- [ ] 4.1 Upload to `UPBee/spicerush-moe/experts/<strategy>/` with `MODEL_CARD.md`
