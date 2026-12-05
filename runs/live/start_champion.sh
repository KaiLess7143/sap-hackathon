#!/usr/bin/env bash
# Usage: SERVER=https://host TEAM="Team X" KEY=... TICKS=<playingTicks> [GAME=id] ./runs/live/start_champion.sh
# The key goes to the launcher through the environment only (never on argv).
set -euo pipefail
: "${SERVER:?set SERVER}" "${TEAM:?set TEAM}" "${KEY:?set KEY}" "${TICKS:?set TICKS (organizer playingTicks)}"
export SPICERUSH_API_KEY="$KEY"; unset KEY
cd "$(git rev-parse --show-toplevel)"
exec python -m bot.training.play_live --bot rule:champion --server "$SERVER" --team "$TEAM" \
  --game "${GAME:-}" --playing-ticks "$TICKS" --log-dir "runs/live/$(date -u +%Y%m%dT%H%M%SZ)-champion"
