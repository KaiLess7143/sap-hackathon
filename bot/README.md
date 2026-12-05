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
scripts/run-match.sh              # 3 rivals, 200 playing ticks (default)
scripts/run-match.sh 7            # up to 7 rivals (fills the whole lobby)
scripts/run-match.sh 3 2000       # longer match: 2000 playing ticks
```

Each rival reference bot runs with a different `--bid-multiplier` /
`--price-margin` (see the arrays at the top of the script) so you're not
testing against N identical clones. The script:

1. Checks `mvn`, `go`, `curl`, `jq` are installed and that port 8080 is free
   before doing anything.
2. Starts the server, our bot, and the rivals; creates, publishes and starts
   the auction for a practice game.
3. Watch it live at `http://localhost:8080/player/index.html` or the admin
   dashboard while it runs.
4. **Waits for the match to reach `FINISHED`**, then prints the final
   leaderboard and saves it to `scripts/.run/results/<timestamp>.json` — no
   need to babysit logs to see how a run went.
5. Stops the server and every bot cleanly (also on Ctrl+C at any point).

Between runs without restarting the server/rivals, use:

```sh
scripts/reset-game.sh
```

All logs land in `scripts/.run/*.log` (gitignored).

## Where strategy goes

- Auction bidding: `bot/internal/auction` (see `openspec/changes/` for the
  design before it's implemented — branch `bot/auction-strategy`)
- Supply contracts + pricing: `bot/internal/supply` and `bot/internal/pricing`
  (branch `bot/supply-pricing`)

See [`../PLAN.md`](../PLAN.md) for the full split.
