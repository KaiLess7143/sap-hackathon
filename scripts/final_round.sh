#!/usr/bin/env bash
# Launch one frozen strategy. Switch between rounds after the current client exits.
set -euo pipefail
[[ $# -ge 1 && $# -le 3 ]] || { echo 'usage: final_round.sh primary|fallback [ticks] [resume]' >&2; exit 2; }
[[ $# -lt 3 || "$3" == resume ]] || { echo 'Third argument must be resume' >&2; exit 2; }
case "$1" in
  primary) BOT=apex ;;
  fallback) BOT=apex_closeout ;;
  *) echo 'Choose primary or fallback' >&2; exit 2 ;;
esac
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$ROOT"
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum --quiet -c releases/final-r2-apex-v2.sha256
elif command -v shasum >/dev/null 2>&1; then
  shasum -a 256 -c releases/final-r2-apex-v2.sha256 >/dev/null
else
  echo 'Missing SHA-256 checker (sha256sum or shasum)' >&2
  exit 2
fi
# Use the validated REST client for the first round.
export SPICERUSH_REUSE_HTTP=0
export SPICERUSH_FINAL_LOCKED_PARAMS=1
if [[ $# -eq 3 ]]; then export SPICERUSH_RESUME_CURRENT=1; fi
exec bash scripts/play_final_apex.sh "$BOT" "${2:-500}"
