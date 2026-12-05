## Context

Team plan (2026-12-05, deadline ~17 h): Kayus catalogs strategies as rule bots, one MLP expert is
trained per strategy (imitation, then PPO with a KL penalty to its own start), the experts are merged
into a Soft MoE behind an attention router, and the MoE trains in a league. Every step reads and
writes this interface. `env.py` v5 stays for old checkpoints used as rivals.

## Goals / Non-Goals

**Goals:** one encoder for simulator and live; actions fine enough for supplier-queue priority,
small bid raises and unit pricing; imitation data from any rule bot; rival memory within and across
games.

**Non-Goals:** the router and the experts themselves (`add-moe-router`), training loops
(`train-strategy-experts`, `train-moe-league`), changes to the simulator's rules.

## Decisions

**D1. Flat vector for experts, tokens for the router.** Upcycling copies one MLP into every expert,
so experts need a fixed input. The router needs variable-size sets (stores, rivals), so it gets
tokens. Both are views of one `Observation` built by one function, so they cannot disagree.
Alternative rejected: experts over pooled transformer output; it couples expert training to the
router and blocks step 2 until step 4.

**D2. Caps 32/12/10/31.** The default map is 24/8/7 with 20 teams; the caps leave room for an
organizer map without blowing up the flat vector (largest block: 32×10 store×supplier contract
features ×5 = 1,600). Beyond the caps, live play falls back to the rule bot.

**D3. Prices count down from the reservation price.** Demand is zero at or above the reservation
price (`willingDemand = round(maxDemand × (1 − price/reservation))`), so the grid starts at
reservation − 1 and steps down by 2 for 32 choices. This works on any map without knowing supplier
prices. Choice 32 is the shield price ceil(reservation) (zero demand), for the refund cycle and empty
shelves (S7); the recorder maps any bot price at or above the reservation price to it. Cancel targets
the live contract of the store with the lowest end tick (then id), so a cancel at `endTick - 1` works (S4).

**D4. Bids relative to the visible high bid, plus cash fractions.** The official 10-second rounds
are won by small raises over the visible bid; the cash fractions give the jump bids rule bots use on
the first store. The old 20% cash reserve moves out of the mapping into strategies (spec: no hidden
strategy).

**D5. Markup in whole units.** Supplier queues sort by `offeredPrice` descending, then arrival. +1
over list price beats every list-price offer; percent markups on a 20-unit price could not express +1.

**D6. Recording by intercepting engine calls.** A recorder wraps the engine during a rule bot's
turn, collects `submit_bid`, `set_price`, `sign_contract`, `cancel_contract`, and maps each to the
nearest choice (bids: nearest by amount among legal choices; price: nearest grid price; quantity and
duration: nearest fraction). Calls with no counterpart (a second sign on the same store in one tick)
keep the first and count the rest as conversion error.

**D7. Rival events.** Per rival, a ring buffer of the last 8 public events `(kind, x, y)`:
kind 1.0 = became high bidder (x = amount), kind 0.5 = tick (x = balance change, y = revenue
change); money / starting balance. Stores won are read from public auction results instead.
Built by `PublicMemory`, so simulator and live share it.

**D8. Cross-game memory file.** JSON keyed by `teamName`, written at FINISHED and read at LOBBY.
Path from `--rival-memory` (default `rival_memory.json` next to the run's logs). Teams are anonymous
in the simulator, so training samples a synthetic history per rival style.

**D9. Quantity fits the free supplier capacity.** Found while testing the recorder: a supplier
activates QUEUED contracts whole, by offered price then arrival, so an order a few units over the
free capacity stays QUEUED until it expires. Quantity choices are 16 fractions of min(shelf, free
capacity) and the recorder rounds down. Measured over 5 seeds in a 20-bot lobby, rule bots played
through the interface did better than the originals (StrongBot 10,970 to 45,557 mean net worth,
AdaptiveBot 36,160 to 58,139, MultiSupplier 81,488 to 93,992), because the originals' fixed
quantities got stuck in queues. So the replay test requires "not worse than 95%", not "within 5%".

## Entity token features

All values scaled to roughly [0, 1]. `starting_balance` scales money; populations scale by 500.

| Token | Features |
|---|---|
| global | phase one-hot (4), tick/playing ticks, auction progress, stores left / teams without a store, reservation price/100, time left in round |
| self | cash, owned stores/2, live contracts/max, stock and price per owned store, bid cooldown left |
| store | zones served (multi-hot 12), population covered, shelf/500, rating/5, owner = me / rival / none, round open, visible high bid, I lead, time left |
| supplier | price/30, capacity/1000, used capacity share, mean use over last 5 ticks, my live quantity there |
| zone | population/500, stores serving it, stores owned there by me / by rivals |
| rival | balance, last balance change, total revenue, stores owned, bids count / mean / max, 8 events × 3, cross-game stats (6) + "new" flag |

The flat vector concatenates global, self, every store, supplier and zone token (padded to caps),
the store×supplier own-contract block (as v5), and a 6-number summary per rival slot.

## Risks / Trade-offs

- Finer heads (32 prices) are slower for PPO to explore → mitigated by imitation pretraining.
- Removing the cash reserve lets a bad expert go broke → the KL anchor to its rule bot keeps the
  reserve its teacher had.
- Imitation conversion error above 5% for some bot → that bot's spec is changed, not the interface.

## Migration Plan

`interface.py` is new; `env.py` v5 and its checkpoints keep working. `SpiceRushEnv` gets an
`interface_version` switch; v6 is the default for new configs only.

## Open Questions

None blocking. Exact `PublicMemory` event extraction for the live adapter is confirmed in task 5.
