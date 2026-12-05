# Shared skeleton (`CatalogBot` in `rival_styles.py`)

Every catalog bot is this skeleton with some settings changed. Money settings are fractions of the starting balance.

## Auction
- Store value V = 0.62 × demand per customer × (p* − c) × marginal customers × ticks × 0.96, with p* = (R + c) / 2,
  c = cheapest supplier price, R = reservation price; customers capped by shelf capacity.
- Patient cap = shade × (V − patience × V of the store still expected later), at least min(cheap_frac, shade × V),
  at most cash − reserve_frac per open slot and max_bid_frac.
- Qualification (S1): with no store, if the stores left cannot cover rival demand + margin_rounds, the cap rises to
  secure_frac × V (reserve may be spent). With one round left the cap is 95% of cash.
- Never above the richest eligible rival's cash + 1.
- `timing="snipe"`: bid only when at most snipe_ms (1100 ms) remain. `timing="open"`: answer every outbid,
  with steps large enough to reach the cap before the deadline.
- Bid = high + step_frac × high + 50; the full cap when securing and jump_when_securing.

## Pricing
- Best price for the current customer share at the effective unit cost, plus price_offset.
- Shield (S7): empty shelf → price ceil(R); scarce stock → raise until demand fits the stock.
- Last tick: price to sell what is left, valued at c.

## Supply
- Target per tick = min(shelf, demand × buffer); choose the contract length with the lowest cost per useful tick.
- Offer list price + premium, never above the next supplier's list price.
- Order never exceeds supplier capacity − used − own queued − headroom × capacity.
- A contract still QUEUED after a tick is cancelled and that supplier is skipped for 2 ticks.
- Refund cycle (S4): cancel at end tick − 1.

Sources: `research/strategy/STRATEGII.md` (S1–S13), `06-champion-ablation.md`, `05-opponents-and-tournament.md`.
