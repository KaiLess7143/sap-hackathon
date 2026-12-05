## Why

Step 6: play the chosen agent on the real server through `live.py`, with a safe fallback, and decide
by the selection rule whether the MoE or the best rule bot enters the competition.

## What Changes

- `live.py` bot kinds `expert:<path>` and `moe:<path>` using the v6 interface.
- Fallback to the champion rule bot on `InterfaceCapacityError`, any model exception, or a decision
  slower than its deadline.
- Decision loop timing per Victor's research: contracts sent right after the `tick` event, auction
  decisions every cooldown and a final bid at `deadline - delta` (delta from measured RTT).
- Selection report: candidates vs best rule bot on unused seeds, held-out styles, and at least 3
  real-server games with 10-second rounds.

## Capabilities

### New Capabilities
- `live-deployment`: running a v6 agent on the server and choosing what enters.

## Impact

`bot/training/live.py`, new `bot/training/live_v6.py`, tests, `openspec/changes/deploy-live-moe/results/`.
