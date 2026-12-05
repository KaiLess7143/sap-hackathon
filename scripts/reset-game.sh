#!/usr/bin/env bash
# Resets a running local SpiceRush server back to a fresh LOBBY, without
# restarting it. Useful between iterations of run-match.sh when you want to
# tweak your bot and try again quickly. See README.md "9. Reset".
set -euo pipefail

SERVER="${SPICERUSH_SERVER:-http://localhost:8080}"
ADMIN_SECRET="${SPICERUSH_ADMIN_SECRET:-changeme-local}"

if ! curl -sf "$SERVER/admin/lobby" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null 2>&1; then
  echo "No server answering at $SERVER — nothing to reset." >&2
  exit 1
fi

curl -sf -X POST "$SERVER/admin/reset" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null
echo "Reset. Server is back in a fresh LOBBY at $SERVER."
