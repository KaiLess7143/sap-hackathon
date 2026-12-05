# bot

Our SpiceRush bot. `internal/client` is a minimal REST + SSE client for the
game server (see `../../SpiceRush/README.md` and `docs/GAME_MANUAL.md` for the
API itself). `cmd/bot` is currently just a skeleton: it connects, identifies
the team and logs every event — no strategy yet.

## Run it standalone

```sh
cd bot
go run ./cmd/bot --api-key alpha-key-0000000100000000000000
```

## Run a full practice match (server + our bot + reference bots)

```sh
scripts/run-match.sh        # 3 rival reference bots by default
scripts/run-match.sh 7      # up to 7 rivals (fills the whole lobby)
```

Watch it live at `http://localhost:8080/player/index.html` or the admin
dashboard. Ctrl+C stops the server and every bot.

## Where strategy goes

- Auction bidding: `bot/internal/auction` (see `openspec/changes/` for the
  design before it's implemented — branch `bot/auction-strategy`)
- Supply contracts + pricing: `bot/internal/supply` and `bot/internal/pricing`
  (branch `bot/supply-pricing`)

See [`../PLAN.md`](../PLAN.md) for the full split.
