#!/usr/bin/env bash
# Supply the confirmed final URL and expected account name. Token uses a hidden prompt.
set -euo pipefail
[[ $# -eq 2 ]] || { echo 'usage: SERVER=https://... EXPECTED_TEAM="..." play_final_apex.sh BOT TICKS' >&2; exit 2; }
: "${SERVER:?Set SERVER to the confirmed final HTTPS URL}"
: "${EXPECTED_TEAM:?Set EXPECTED_TEAM to the final account name}"
if [[ -z "${SPICERUSH_API_KEY:-}" ]]; then
  read -r -s -p 'Team key: ' SPICERUSH_API_KEY
  echo >&2
fi
export SPICERUSH_API_KEY
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
PY=${PYTHON:-/tmp/winner-main-venv/bin/python}
[[ -x "$PY" ]] || { echo "Python unavailable: $PY" >&2; exit 2; }
cd "$ROOT"
EXTRA=()
if [[ "${SPICERUSH_RESUME_CURRENT:-0}" == 1 ]]; then EXTRA+=(--resume-current); fi
exec env PYTHONPATH="$ROOT" "$PY" -u scripts/final_apex_standby.py --bot "$1" --ticks "$2" \
  --server "$SERVER" --expected-team "$EXPECTED_TEAM" "${EXTRA[@]}"
