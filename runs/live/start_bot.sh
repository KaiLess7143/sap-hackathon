#!/usr/bin/env bash
# Usage: BOT=rule:champion SERVER=https://host TEAM="Team X" KEY=... TICKS=<playingTicks> [GAME=id] [NO_SNIPE=1] [AVOID_TEAMS=UPBee,UPBee2] ./runs/live/start_bot.sh
# SUPERVISE: use ./runs/live/supervise.sh (same env) to restart on exit before FINISHED.
# Run once per bot/team, in parallel if you like: separate processes, logs in runs/live/<UTC>-<bot>-<team>/.
# The key goes to the launcher through the environment only (never on argv).
set -euo pipefail
: "${BOT:?set BOT, e.g. rule:champion}" "${SERVER:?set SERVER}" "${TEAM:?set TEAM}" "${KEY:?set KEY}" "${TICKS:?set TICKS (organizer playingTicks)}"
export SPICERUSH_API_KEY="$KEY"; unset KEY
cd "$(git rev-parse --show-toplevel)"
tag=$(printf '%s-%s' "${BOT##*:}" "$TEAM" | tr -c 'A-Za-z0-9_\n-' '_')
exec "${PYTHON:-python3}" -m bot.training.play_live --bot "$BOT" --server "$SERVER" --team "$TEAM" \
  ${NO_SNIPE:+--no-snipe} ${AVOID_TEAMS:+--avoid-teams "$AVOID_TEAMS"} \
  --game "${GAME:-}" --playing-ticks "$TICKS" --log-dir "runs/live/${RUNSTAMP:-$(date -u +%Y%m%dT%H%M%SZ)}-$tag${SUFFIX:+-$SUFFIX}"
