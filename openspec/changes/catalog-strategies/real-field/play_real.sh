#!/usr/bin/env bash
# Join the real game with one bot. Run it yourself in a terminal; the team key is typed there (hidden),
# never written to a file, to the command line or to the logs.
#
#   bash play_real.sh BOT TICKS ["Team A,Team B"]
#     BOT    a rule bot: winner, bargain_hunter_live, champion, ...
#     TICKS  the organizers' number of playing ticks (the server does not publish it)
#     third  our other teams in the same game, so we do not outbid each other
set -euo pipefail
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
PYTHONPATH=. "$PY" -u openspec/changes/catalog-strategies/real-field/wait_game.py "$SERVER"
PYTHONPATH=. exec caffeinate -i "$PY" -u -m bot.training.play_live --bot "rule:$1" \
  --server "$SERVER" --playing-ticks "$2" --no-snipe \
  --avoid-teams "${3:-}"
