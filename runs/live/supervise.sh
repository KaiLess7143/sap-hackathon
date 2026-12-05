#!/usr/bin/env bash
# Watchdog: same env as start_bot.sh. Restarts the bot (it resumes from server state) whenever it exits
# non-zero before the game is FINISHED; exit 0 (= finished) ends the loop. Restart logs land in the first
# run's dir stamp with suffix -rN. SIGTERM/SIGINT stop the supervisor and the bot. MAX_RESTARTS (default 200).
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
export RUNSTAMP="${RUNSTAMP:-$(date -u +%Y%m%dT%H%M%SZ)}"
child=0; stop=0
trap 'stop=1; [ "$child" != 0 ] && kill -TERM "$child" 2>/dev/null' TERM INT
n=0
while :; do
  SUFFIX="${SUFFIX_BASE:+$SUFFIX_BASE-}$([ "$n" -gt 0 ] && echo "r$n")" ./runs/live/start_bot.sh & child=$!
  wait "$child"; rc=$?
  if [ "$stop" = 1 ]; then wait "$child" 2>/dev/null; exit 0; fi
  [ "$rc" = 0 ] && exit 0
  n=$((n+1)); [ "$n" -gt "${MAX_RESTARTS:-200}" ] && { echo "supervise: too many restarts" >&2; exit 1; }
  echo "supervise: bot exited rc=$rc before FINISHED, restart $n in 2s" >&2; sleep 2
done
