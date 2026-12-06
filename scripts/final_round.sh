#!/usr/bin/env bash
# Launch one frozen strategy. Switch between rounds after the current client exits.
set -euo pipefail
[[ $# -ge 1 && $# -le 2 ]] || { echo 'usage: final_round.sh primary|fallback [ticks]' >&2; exit 2; }
case "$1" in
  primary) BOT=apex_closeout ;;
  fallback) BOT=apex ;;
  *) echo 'Choose primary or fallback' >&2; exit 2 ;;
esac
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
sha256sum --quiet -c releases/final-r1.sha256
# Use the validated REST client for the first round.
export SPICERUSH_REUSE_HTTP=0
export SPICERUSH_FINAL_LOCKED_PARAMS=1
exec bash scripts/play_final_apex.sh "$BOT" "${2:-500}"
