# Implementation notes (Patrick's agent)

- Flat vector: 2,727 numbers. Tokens: 87 (1 global, 1 self, 32 stores, 10 suppliers, 12 zones,
  31 rivals) x 44 features (6 type one-hot + up to 38 values). Default map fills 59 of 87.
- Recorder conversion error, mean per decision over 5 seeds in a 20-bot lobby:
  StrongBot 0.016, AdaptiveBot 0.019, MultiSupplier 0.025, DynamicEconomist 0.111
  (DynamicEconomist signs several contracts per store per tick; only the first is expressible).
- Played through the interface, rule bots score higher than the originals: quantities round down to
  the supplier's free capacity, so their orders stop sitting QUEUED until expiry (design D9).
- `live.py play --rival-memory FILE` loads per-teamName stats at start and updates them at FINISHED;
  `match` gives each team process its own file.
- v6 checkpoints: `checkpoint.v6_payload` / `validate_v6`; no map fingerprint (pointer heads).
