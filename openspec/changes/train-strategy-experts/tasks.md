Owner: Patrick's agent (code by Sonnet subagents). Files: `bot/training/env_v6.py`,
`bot/training/experts/**`, `bot/training/configs/experts/**`, `bot/training/tests/test_experts.py`.

## 1. Environment and policy
- [x] 1.1 `env_v6.py`: learner seat via `interface.py`, roster config, D5 auction timing, reward and no-store penalty
- [x] 1.2 `experts/policy.py`: `ExpertPolicy` (flat + slot one-hot, heads per `interface.HEADS`, value head), masked sampling and log-probs

## 2. Data and BC
- [x] 2.1 `experts/datagen.py`: multiprocessing games, `InterfaceBot` recording, shards (`.pt`) with seeds
- [ ] 2.2 `experts/bc.py`: masked CE training, held-out accuracy per head, checkpoint via `v6_payload`
- [ ] 2.3 Acceptance run: BC expert vs teacher, 50 paired seeds (deferred until real teachers from `catalog-strategies` exist)
- [x] 2.4 Input normalisation: `flat_mean` / `flat_std` computed on the training shards, stored in the checkpoint (`state_dict` buffers, so MoE checkpoints keep them) and applied in `ExpertPolicy` before the first layer (see design D6) (run 20261205-2115-patrick-experts-bot-fix)

## 2b. Tournament adapter
- [x] 2.5 `experts/bot.py`: `V6ExpertBot` wraps an expert checkpoint (`validate_v6`, normalisation from 2.4, greedy or sampled heads, `InterfaceBot`-style v1 actions) so `tournament/common.py` `load_expert` can run `expert:<checkpoint>` participants (see design D7) (run 20261205-2115-patrick-experts-bot-fix)

## 3. PPO with KL
- [x] 3.1 `experts/ppo_kl.py`: PPO on `env_v6`, KL to frozen BC expert, per-phase advantage normalization (run 20261205-2140-patrick-r5-ppotests)
- [ ] 3.2 Acceptance run: fine-tuned vs BC, 50 paired seeds; agreement matrix vs all teachers (deferred until real teachers exist)

## 4. Publish
- [ ] 4.1 Upload to `UPBee/spicerush-moe/experts/<strategy>/` with `MODEL_CARD.md`

## Status notes (2026-12-05, Claude)
- Ticked above: only what is on `main` with tests (1.1, 1.2, 2.1). `experts/` currently holds `datagen.py` and `policy.py` only.
- An earlier session also ran imitation-learning (BC) training and RL fine-tuning, but that code and its runs were never pushed and are lost. Tasks 2.2, 3.1, 3.2 stay unticked and must be redone.
- Acceptance runs (2.3, 3.2) and anything else that needs trained experts wait until real teachers exist (`catalog-strategies` 2.2).
