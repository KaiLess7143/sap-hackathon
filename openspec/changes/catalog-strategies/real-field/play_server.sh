#!/usr/bin/env bash
# Keep one bot playing on a Linux server: waits in the lobby, plays, waits for the next game, and starts
# again after any error. Run it inside tmux so that it survives closing the SSH connection.
# The key is typed once (hidden) and lives only in this process.
#
#   tmux new -s winner
#   bash openspec/changes/catalog-strategies/real-field/play_server.sh winner 500 ["Team A,Team B"]
#   Ctrl-B then D leaves it running; `tmux attach -t winner` comes back; Ctrl-C stops it.
set -uo pipefail
[ $# -ge 2 ] || { sed -n '2,9p' "$0"; exit 1; }
cd "$(dirname "$0")/../../../.."
PY=bot/training/.venv/bin/python
[ -x "$PY" ] || PY=python3
if [ -z "${SPICERUSH_API_KEY:-}" ]; then
  read -r -s -p "Team key for $1 (not shown): " SPICERUSH_API_KEY
  echo
fi
export SPICERUSH_API_KEY
SERVER="${SERVER:-https://sap-hackathon-2026.durlea.com}"
trap 'exit 130' INT TERM
while true; do
  if PYTHONPATH=. "$PY" -u openspec/changes/catalog-strategies/real-field/wait_game.py "$SERVER"; then
    params=()
    params_file="${SPICERUSH_PARAMS_FILE:-runs/live-params/$1.json}"
    [ ! -f "$params_file" ] || params=(--params-file "$params_file")
    PYTHONPATH=. "$PY" -u -m bot.training.play_live --bot "rule:$1" --server "$SERVER" \
      --playing-ticks "$2" --no-snipe --avoid-teams "${3:-}" "${params[@]}"
  fi
  echo "$(date +%T) again in 10 s (Ctrl-C to stop)"
  sleep 10
done
