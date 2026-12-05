#!/usr/bin/env bash
# Start one play_live process per line of teams.txt ("<bot> <team> <key>"), with the lessons of game 1:
# 500 playing ticks, browser User-Agent (in live.py), --no-snipe, --avoid-teams = all our teams,
# deps from pydeps (yaml + numpy), preflight of every key, full logs under runs/live/<UTC>-<bot>-<team>/.
set -euo pipefail
S=/tmp/claude-1000/s/558095640590/scratchpad
REPO=$S/sap-hackathon
SERVER=${SERVER:-https://sap-hackathon-2026.durlea.com}
TICKS=${TICKS:-500}
TEAMS=${TEAMS_FILE:-/workspace/work/AI/SAP-hackitall/tools/teams.txt}
UA="Mozilla/5.0 (X11; Linux x86_64) spicerush-bot/1.0"
export PYTHONPATH=/workspace/work/AI/SAP-hackitall/tools/pydeps

cd "$REPO"; git pull -q --rebase 2>/dev/null || true; git log --oneline -1
python3 -c "import numpy, yaml, bot.training.play_live" || { echo "PREFLIGHT FAIL: imports"; exit 1; }
python3 -m bot.training.play_live --help | grep -q -- --no-snipe || { echo "PREFLIGHT FAIL: no --no-snipe"; exit 1; }

ours=$(awk -F'|' 'NF==3{print $2}' "$TEAMS" | paste -sd, -)
ok=1
while IFS='|' read -r bot team key; do
  [ -z "${key:-}" ] && continue
  me=$(curl -s --max-time 10 -A "$UA" -H "X-Api-Key: $key" "$SERVER/teams/me" | python3 -c "import json,sys; print(json.load(sys.stdin).get('teamName',''))" 2>/dev/null || true)
  if [ "$me" != "$team" ]; then echo "PREFLIGHT FAIL: key for $team answers as '$me'"; ok=0; fi
  python3 -c "from bot.training.simulator.rival_styles import STYLES; assert '$bot' in STYLES" 2>/dev/null || { echo "PREFLIGHT FAIL: unknown bot $bot"; ok=0; }
done < "$TEAMS"
[ "$ok" = 1 ] || exit 1
first_key=$(awk -F'|' 'NF==3{print $3; exit}' "$TEAMS")
phase=$(curl -s --max-time 10 -A "$UA" -H "X-Api-Key: $first_key" "$SERVER/game/state" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['phase'], d.get('gameName'), d.get('tick'))")
echo "game: $phase | ticks=$TICKS | ours=$ours"
[ "${DRY_RUN:-0}" = 1 ] && { echo "DRY RUN: preflight ok, nothing started"; exit 0; }

ts=$(date -u +%Y%m%dT%H%M%SZ)
while IFS='|' read -r bot team key; do
  [ -z "${key:-}" ] && continue
  game=$(echo "$phase" | cut -d' ' -f2- | sed 's/ [0-9]*$//')
  # watchdog: restart on any non-zero exit (crash), stop on exit 0 (FINISHED) or after 200 restarts;
  # each attempt logs to its own dir (-r1, -r2, ...) so nothing is overwritten.
  SPICERUSH_API_KEY=$key nohup setsid bash -c '
    n=0
    while :; do
      d=runs/live/'"$ts-$bot-${team// /_}"'; [ $n -gt 0 ] && d=$d-r$n
      mkdir -p "$d"
      python3 -u -m bot.training.play_live --bot "rule:'"$bot"'" --server "'"$SERVER"'" --team "'"$team"'" \
        --game "'"$game"'" --playing-ticks '"$TICKS"' --no-snipe --avoid-teams "'"$ours"'" \
        --log-dir "$d" > "$d/stdout.log" 2>&1 < /dev/null && break
      n=$((n+1)); [ $n -ge 200 ] && break
      sleep 2
    done' > /dev/null 2>&1 < /dev/null &
  echo "started $bot as $team -> runs/live/$ts-$bot-$team (watchdog)"
done < "$TEAMS"
