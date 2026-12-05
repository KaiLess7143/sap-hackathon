## Decisions

**D1. Inference on CPU** in the live process; the MoE forward pass is under 5 ms, far below the
500 ms bid cooldown.

**D2. RTT** measured in LOBBY with 20 `GET /game/state` calls; delta = max(40 ms, p99 + 20 ms).

**D3. Fallback bot** = `champion` from `STYLES` once ported by `catalog-strategies`; until then
`multi_supplier`.
