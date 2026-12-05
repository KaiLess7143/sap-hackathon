Owner: Patrick's agent (code by a Sonnet subagent). Files: `bot/training/moe/**`,
`bot/training/tests/test_moe.py`.

- [x] 1.1 `moe/model.py`: `ContextEncoder`, `Router`, `MoEPolicy` (loads `ExpertPolicy` checkpoints, freeze switch)
- [x] 1.2 Mixture per head with masks (D2); log-prob and entropy for PPO
- [x] 1.3 Auxiliary heads (D5) and `moe/losses.py` (aux losses, load balancing D4)
- [x] 1.4 Save/load as `v6_payload(kind="moe")`, expert list in `extra`
- [x] 1.5 Tests: one-hot router equals expert; padding ignored; frozen experts no grad; save/load round trip
