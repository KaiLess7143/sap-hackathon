# Live games

Launch a real game with `rule:champion` (rule bots never import torch; Python 3 stdlib only):

```
python -m bot.training.play_live --bot rule:champion --server https://<HOST> --team "<team name>" \
    --key <API_KEY> --playing-ticks <N> [--game <id>] \
    --log-dir runs/live/$(date -u +%Y%m%dT%H%M%SZ)-champion
```

- `--playing-ticks` is the organizer's `playingTicks` (and `--max-contract-fraction`, default 0.1).
- `--key` may be replaced by the env var `SPICERUSH_API_KEY` (keeps it out of the shell history).
- Start it in LOBBY so it catches every auction round. It retries until the game is published.
- Stdout shows `LIVE ...` lines. Ctrl-C / SIGTERM stops cleanly and writes the summary.

## Logs (in the log dir, append-only, flushed per line, the key is REDACTED everywhere)

| file | content |
|---|---|
| `http.jsonl` | every request (method, path, body) and reply (status, body, ms) |
| `events.jsonl` | every SSE event raw and parsed, opens, closes, reconnects, parse errors |
| `decisions.jsonl` | every decision: tick, phase, observation, action, requests sent, fallback reason, compute ms, deadline margin ms |
| `errors.log` | every exception with traceback (empty is good) |
| `summary.md` | outcome, final score and rank, counts, timings, final leaderboard |

## After the game

```
git add runs/live/<dir> && git commit -m "live: <game> champion logs" && git pull --rebase && git push
```

Check `grep -c REDACTED` and `grep -r <key> runs/live/<dir>` (must print nothing) before pushing.

## Several bots at once

`BOT=rule:two_store SERVER=... TEAM=... KEY=... TICKS=... ./runs/live/start_bot.sh` (one process per team; `start_champion.sh` fixes BOT to rule:champion). Logs go to `runs/live/<UTC>-<bot>-<team>/`, nothing is shared.
