## Decisions

**D1. Loading candidates.** `rule:<style>`, `v5:<checkpoint>`, `expert:<checkpoint>`,
`moe:<checkpoint>`; v6 kinds use `interface.py` and `validate_v6`.

**D2. Defaults.** 50 selection seeds, 50 held-out seeds, 20 teams, default map, 10-second rounds,
auction decisions every 500 ms for the final selection.
