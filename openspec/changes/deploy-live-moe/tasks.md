Owner: Patrick's agent (code by a Sonnet subagent). Files: `bot/training/live.py` (make_bot only),
`bot/training/live_v6.py`, `bot/training/tests/test_live_v6.py`, `openspec/changes/deploy-live-moe/results/**`.

- [ ] 1.1 `live_v6.py`: v6 bot adapter (expert and MoE), RTT measurement, deadline bids
- [ ] 1.2 Fallback logic and logging
- [ ] 1.3 Tests with FakeClient: fallback on capacity error and on exception
- [ ] 1.4 Real-server runs and selection report
