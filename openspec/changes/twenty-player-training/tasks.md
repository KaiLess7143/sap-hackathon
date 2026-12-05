# Tasks

## 1. Observation and compatibility

- [x] 1.1 Extend the fixed observation to 19 public rival slots, bump its version, and verify a 20-team encoding plus zero padding in unit tests.
- [x] 1.2 Implement explicit V4-to-V5 policy transfer with a fresh optimizer; verify identical logits on the same ten-player state and rejection of an ordinary V4 load.

## 2. Twenty-player experiments

- [x] 2.1 Add a separate 19-opponent config and make strategic evaluation reject smaller rosters; verify a smoke episode has 20 teams and reports store qualification.
- [x] 2.2 Transfer the best V4 actor, train a V5 imitation or PPO candidate, and record commands, seeds, and checkpoint paths in a dated `svai/` update.
- [x] 2.3 Compare direct and learned candidates on at least 50 held-out seeds with seat rotation; verify score deviation, rank, and store qualification are reported.
- [ ] 2.4 Make every rule opponent pursue a first store, penalize every unqualified candidate in tournament scoring, and retest crowded 20-player qualification.

## 3. Official-server integration

- [x] 3.1 Run a 20-team local official-server match with the selected strategies and record the leaderboard and limitations in a dated `svai/` update.

## Workflow follow-up

- Archive after the 20-player comparison and official-server validation are complete.
