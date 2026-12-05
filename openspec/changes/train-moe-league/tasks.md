Owner: Patrick's agent (code by a Sonnet subagent). Files: `bot/training/moe/train.py`,
`bot/training/moe/league.py`, `bot/training/configs/moe/**`, `bot/training/tests/test_moe_train.py`.

- [ ] 1.1 League sampler (40/30/20/10), held-out check, synthetic rival memory (D2)
- [ ] 1.2 Phase 1: supervised router + aux heads on playout labels; PPO router-only
- [ ] 1.3 Phase 2: full PPO + expert KL + load balancing; collapse alarm
- [ ] 1.4 Three combination configs; checkpoints every 10 updates; HF upload of the best
