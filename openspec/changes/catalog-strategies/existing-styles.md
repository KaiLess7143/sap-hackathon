# The 12 existing `STYLES` (task 1.3)

No key is removed or renamed. None of them is a teacher: teachers are the bots in `CATALOG`.

| style | verdict | why |
|---|---|---|
| strong | keep as rival | simple baseline used by tests and benchmarks |
| adaptive | keep as rival | crowded-lobby baseline; the catalog replaces it as teacher |
| high_bidder | keep as rival | overpaying opponent |
| price_cutter | keep as rival | low-price opponent |
| supplier_hoarder | keep as rival | fills supplier queues; does not respect free capacity |
| multi_supplier | keep as rival | strongest of the old styles |
| style_switcher | held out | reserved by `evaluate-candidates` |
| sloppy | keep as rival | weak opponent |
| dynamic_economist | keep as rival | value-based opponent |
| fast_adaptive | held out | reserved by `evaluate-candidates` |
| conservative_investor | keep as rival | timid opponent |
| zone_portfolio | held out | reserved by `evaluate-candidates` |

Candidates from `tune-strategy-bots` D1 not written:
- `rating_cutter` (low price, then higher): it copies the held-out `style_switcher`.
- `refund_cycler`: the refund cycle and endgame rules are already in the skeleton, so it equals `champion`.
