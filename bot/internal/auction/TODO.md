# TODO — auction strategy (this branch: `bot/auction-strategy`)

Scope: decide which stores to bid on and how much, using `bot.internal.client`
(already built on `main`). Don't touch `internal/supply` or `internal/pricing`
— that's the other laptop's branch (`bot/supply-pricing`), to avoid merge
conflicts.

## Before writing code

Open an OpenSpec change (`/openspec-propose`) describing the bidding heuristic
you're going with and why, per [`CLAUDE.md`](../../../CLAUDE.md) §3. See
[`PLAN.md`](../../../PLAN.md) §1 for the starting heuristic agreed so far:

- Bid on a store only if `estimated_value × safety_factor < remaining_budget`.
- `estimated_value` = simple heuristic (zone population / number of
  competitors in the zone) — refine this as needed, but write down the
  reasoning in the OpenSpec change.

## Relevant API

- `GET /game/state` — phase, tick, `auctionSettings`
- `POST /auction/bid` — `{"roundId": int, "amount": float}` (see
  `client.BidRequest` / `client.Client.Bid`)
- SSE events carry the current round + current high bid — see
  `docs/GAME_MANUAL.md#auction` in the SpiceRush repo for the exact event
  shapes and round-closing rules (sequential vs. `ZONE_PARALLEL`).

## Suggested shape

A small package `internal/auction` with a `Strategy` type that:
1. Consumes `client.Event` (auction-round events) from the stream.
2. Decides whether/how much to bid, using `client.TeamInfo` for remaining
   budget.
3. Calls `client.Client.Bid`.

Wire it into `cmd/bot/main.go` once it's working — coordinate with the other
branch on how `main.go` merges both strategies (probably: each strategy is a
goroutine reading from the same event channel).

## Test it

`scripts/run-match.sh` starts a full practice game with reference bots as
rivals — use it to see your bidding logic against real competition before
opening the PR.
