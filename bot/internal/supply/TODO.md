# TODO — supply contracts + pricing (this branch: `bot/supply-pricing`)

Scope: once we own a store (after the auction), decide which supplier
contracts to sign and what price to set. Uses `bot.internal.client` (already
built on `main`). Don't touch `internal/auction` — that's the other laptop's
branch (`bot/auction-strategy`), to avoid merge conflicts.

## Before writing code

Open an OpenSpec change (`/openspec-propose`) describing the contract and
pricing heuristic you're going with and why, per
[`CLAUDE.md`](../../../CLAUDE.md) §3. See [`PLAN.md`](../../../PLAN.md) §1
for the starting heuristics agreed so far:

- **Supply**: buy from the cheapest available supplier, quantity = estimated
  consumption. No fine optimization yet — refine as needed, write the
  reasoning down in the OpenSpec change.
- **Pricing**: `reservationPrice / 2` (theoretical revenue-maximizing price
  per `docs/GAME_MANUAL.md`), adjusted ±10% based on remaining stock.

## Relevant API

- `GET /suppliers` — list of suppliers (category, quality tier, cost,
  capacity) — see `client.Supplier`
- `POST /contracts` — `{"supplierId", "storeId", "quantityPerTick",
  "offeredPrice", "durationTicks"}` — see `client.ContractRequest` /
  `client.Client.SignContract`
- `DELETE /contracts/{id}` — see `client.Client.CancelContract`
- `PUT /stores/{id}/pricing` — `{"productCategory", "qualityTier", "price"}`
  — see `client.PricingRequest` / `client.Client.SetPricing`
- `GET /stores/{id}` — store details (rating, capacity) — see `client.Store`

See `docs/GAME_MANUAL.md#contract-lifecycle` and
`docs/GAME_MANUAL.md#playing` in the SpiceRush repo for contract activation
order, max duration, cancellation refund formula, and the rating/demand
formulas pricing should account for.

## Suggested shape

Two small packages:
- `internal/supply`: decides contracts to sign/cancel per owned store.
- `internal/pricing`: decides prices per store/category.

Wire both into `cmd/bot/main.go` once working — coordinate with the other
branch on how `main.go` merges both strategies (probably: each strategy is a
goroutine reading from the same event channel, gated on owning stores).

## Test it

`scripts/run-match.sh` starts a full practice game with reference bots as
rivals — use it to see your supply/pricing logic against real competition
before opening the PR.
