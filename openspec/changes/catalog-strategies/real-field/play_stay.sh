#!/usr/bin/env bash
# Like play_real.sh, but stays: waits connected in the lobby, plays, then waits for the next game.
# The key is typed once per terminal (hidden) and lives only in this process until Ctrl-C.
#
#   bash play_stay.sh BOT TICKS ["Team A,Team B"]
set -uo pipefail
[ $# -ge 2 ] || { sed -n '2,5p' "$0"; exit 1; }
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
  PYTHONPATH=. "$PY" -u openspec/changes/catalog-strategies/real-field/wait_game.py "$SERVER" || exit 1
  PYTHONPATH=. caffeinate -i "$PY" -u -m bot.training.play_live --bot "rule:$1" --server "$SERVER" \
    --playing-ticks "$2" --no-snipe --avoid-teams "${3:-}"
  sleep 10
done
