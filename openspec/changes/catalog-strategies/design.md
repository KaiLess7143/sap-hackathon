## Context

Experts are only as diverse as their teachers. The MoE router can only pick between behaviors that
exist. So the catalog must cover the real strategy space of a 20-team SpiceRush lobby, not just
variants of `StrongBot`. Findings so far (Patrick's and Jerry's runs, 2026-12-05):

- On the real server with 10-second rounds, 12 of 24 stores sold for about 1,000 while contested
  stores went for about 31,000; 6 of 20 teams won no store.
- A second store doubles revenue capacity; bots that own ~1.8 stores (PPO, discrete expert) beat
  one-store bots by 40–80k.
- Supplier queues sort by offered price, then arrival: +1 over list price beats every list-price
  offer, and equal offers lose to earlier ones.
- Demand falls linearly to zero at the reservation price (~3 × mean supplier price).

## Decisions

**D1. Strategy axes.** Cover each axis at least once, then combine:
1. Auction: early jump bid, late snipe in the last seconds, cheap uncontested stores, value-capped
   bidding, second-store hunting, waiting for the fallback store.
2. Pricing: undercut for rating, margin at high price, demand-optimal price, dynamic by stock.
3. Supply: single cheapest supplier, premium (+1..+5) for queue priority, multi-supplier spread,
   just-in-time small contracts, long prepaid contracts.
4. Adaptation: reacts to rival bids, to supplier congestion, to own stock-outs, to end of game.

**D2. Strategy spec template** (`strategies/<name>.md`):

```
# <name>
Idea: one sentence.
Auction: rule (which stores, max price, timing, second store).
Pricing: rule.
Supply: supplier choice, markup, quantity, duration, when to cancel.
Signals used: which public data it reads.
Switches when: conditions that change its behavior.
Should win when: lobby situation where it beats the others.
Sources: manual section, log, paper.
```

**D3. Rule bots subclass `StrongBot`** where it fits, as the existing styles do, and use only engine
calls the live adapter supports (`submit_bid`, `set_price`, `sign_contract`, `cancel_contract`).

**D4. Independence script** (`strategy_independence.py`): plays N seeds with all candidate bots in
the same games, records each bot's decisions through the `define-agent-interface` recorder, then
replays a shared set of states through every bot to compute pairwise action difference. Until the
recorder lands, compare raw engine calls (bid amount within 5%, price within 2, same supplier).

## Risks / Trade-offs

- Too many near-identical bots waste expert-training time → the independence test merges them.
- Too few strategies → a weak MoE. Aim for 8–12 candidates before the test.
