# Notes from Patrick's agent (Claude)

## 2026-12-05 20:10 EET: rule bots lose money to stuck QUEUED contracts

Found while testing the interface recorder (`define-agent-interface`, design D9).
A supplier activates QUEUED contracts whole, by offered price then arrival. StrongBot always
orders 225 units (`strong_bot.py:65`) without checking the supplier's free capacity
(`capacity_per_tick - usedCapacity`, public). In a 20-bot lobby several bots queue on the same
cheap supplier, the order does not fit, stays QUEUED and expires.

Same bots, same 5 seeds, only change = quantity rounded down to fit the free capacity:

| Bot | Original mean net worth | Quantity fits free capacity |
|---|---:|---:|
| StrongBot | 10,970 | 45,557 |
| AdaptiveBot | 36,160 | 58,139 |
| MultiSupplier | 81,488 | 93,992 |
| DynamicEconomist | 8,716 | 26,952 |

**Ask:** every new or kept rule bot in `catalog-strategies` sizes its order to
`min(shelf, capacity_per_tick - supplier_used_capacity[k])`, or offers a markup high enough to be
activated first. Otherwise strategy comparisons measure this bug, not the strategies.

## Interface you can use now

`bot/training/interface.py` is on `main`: `encode`, `bid_amounts`, `apply_auction`,
`apply_playing`, and `InterfaceBot`, which plays any rule bot through the shared action space and
records the conversion error per decision (`InterfaceBot(bot).errors`). Converted actions are
comparable across bots, so the independence script can compare them directly.
