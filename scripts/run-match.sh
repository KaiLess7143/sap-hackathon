#!/usr/bin/env bash
# Starts the SpiceRush server, our bot (Team Alpha), N reference bots as
# rivals with varied playstyles, creates+publishes a practice game, starts
# the auction, then waits for the match to finish and prints+saves the final
# leaderboard. Ctrl+C at any point stops everything cleanly.
#
# Usage: scripts/run-match.sh [num_rivals] [playing_ticks]
#   num_rivals     0-7, default 3
#   playing_ticks  default 200 (at 500ms/tick: ~100s of PLAYING)
#
# Logs: scripts/.run/*.log   Summaries: scripts/.run/results/<timestamp>.json
set -euo pipefail
set -m # job control: each background job gets its own process group, so
       # cleanup can kill the group (mvn/go run fork a child JVM/binary that
       # ignores a signal sent to just the wrapper's PID)

NUM_RIVALS="${1:-3}"
PLAYING_TICKS="${2:-200}"
if (( NUM_RIVALS < 0 || NUM_RIVALS > 7 )); then
  echo "num_rivals must be between 0 and 7" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SPICERUSH_DIR="$(cd "$ROOT/../SpiceRush" && pwd)"
RUN_DIR="$ROOT/scripts/.run"
mkdir -p "$RUN_DIR" "$RUN_DIR/results"

SERVER="http://localhost:8080"
ADMIN_SECRET="changeme-local"
TICK_INTERVAL_MS=500

# --- pre-flight checks ------------------------------------------------------

missing=()
for bin in mvn go curl jq; do
  command -v "$bin" > /dev/null 2>&1 || missing+=("$bin")
done
if (( ${#missing[@]} > 0 )); then
  echo "Missing required tool(s): ${missing[*]}" >&2
  exit 1
fi

if curl -sf "$SERVER/admin/lobby" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null 2>&1; then
  echo "Something is already answering on $SERVER (another run-match.sh still up?)." >&2
  echo "Stop it first (Ctrl+C in its terminal), or run: pkill -f 'game-server.*spring-boot.run.profiles=local'" >&2
  exit 1
fi

# --- team roster: varied rival playstyles -----------------------------------
# bid-multiplier: fraction of balance a rival is willing to bid; price-margin:
# markup over supplier cost. Spread these so rivals aren't all identical,
# which is a more realistic test than N clones of the same reference bot.

declare -a RIVAL_NAMES=("Team Beta" "Team Gamma" "Team Delta" "Team Epsilon" "Team Zeta" "Team Eta" "Team Theta")
declare -a RIVAL_SLUGS=(beta gamma delta epsilon zeta eta theta)
declare -a RIVAL_KEYS=(
  "beta-key-00000000200000000000000"
  "gamma-key-0000000300000000000000"
  "delta-key-0000000400000000000000"
  "epsilon-key-00000050000000000000"
  "zeta-key-00000006000000000000000"
  "eta-key-000000007000000000000000"
  "theta-key-0000000800000000000000"
)
declare -a RIVAL_BID_MULT=(0.2 0.3 0.4 0.5 0.25 0.35 0.45)
declare -a RIVAL_PRICE_MARGIN=(1.1 1.2 1.3 1.4 1.15 1.25 1.35)
ALPHA_KEY="alpha-key-0000000100000000000000"

# --- process management -----------------------------------------------------

PIDS=()
cleanup() {
  echo "Stopping $((${#PIDS[@]})) process group(s)..."
  for pid in "${PIDS[@]}"; do
    kill -TERM -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
  done
  # `set -m` can fail to give background jobs their own process group in some
  # shells/environments (observed: "child setpgid: Operation not permitted"),
  # in which case the kill above only stops the wrapper, not the forked mvn
  # JVM or the binary `go run` compiles. Fall back to matching by command
  # line, scoped tightly to what this script itself started.
  sleep 1
  pkill -f "game-server.*-Dspring-boot.run.profiles=local" 2>/dev/null || true
  pkill -f "cmd/bot --server $SERVER --api-key" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "[1/6] Starting game server..."
( cd "$SPICERUSH_DIR/game-server" && mvn -q spring-boot:run "-Dspring-boot.run.profiles=local" ) \
  > "$RUN_DIR/server.log" 2>&1 &
PIDS+=("$!")

echo "      Waiting for $SERVER to come up..."
up=false
for _ in $(seq 1 60); do
  if curl -sf "$SERVER/admin/lobby" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null 2>&1; then
    up=true
    break
  fi
  sleep 2
done
if [[ "$up" != true ]]; then
  echo "Server never came up after 120s — check $RUN_DIR/server.log" >&2
  exit 1
fi

echo "[2/6] Looking up seeded team IDs..."
TEAMS_JSON="$(curl -sf "$SERVER/admin/teams" -H "X-Admin-Secret: $ADMIN_SECRET")"
alpha_id="$(echo "$TEAMS_JSON" | jq -r '.[] | select(.name=="Team Alpha") | .id')"
if [[ -z "$alpha_id" || "$alpha_id" == "null" ]]; then
  echo "Could not find Team Alpha in /admin/teams — is the local seed loaded?" >&2
  exit 1
fi
participating=("$alpha_id")
for ((i = 0; i < NUM_RIVALS; i++)); do
  name="${RIVAL_NAMES[$i]}"
  id="$(echo "$TEAMS_JSON" | jq -r --arg n "$name" '.[] | select(.name==$n) | .id')"
  if [[ -z "$id" || "$id" == "null" ]]; then
    echo "Could not find $name in /admin/teams" >&2
    exit 1
  fi
  participating+=("$id")
done
roster_json="$(printf '%s\n' "${participating[@]}" | jq -s 'map(tonumber)')"
echo "      Participating team IDs: $roster_json"

echo "[3/6] Starting our bot (Team Alpha) + $NUM_RIVALS reference bot(s) with varied playstyles..."
( cd "$ROOT/bot" && go run ./cmd/bot --server "$SERVER" --api-key "$ALPHA_KEY" ) \
  > "$RUN_DIR/bot-alpha.log" 2>&1 &
PIDS+=("$!")

for ((i = 0; i < NUM_RIVALS; i++)); do
  key="${RIVAL_KEYS[$i]}"
  slug="${RIVAL_SLUGS[$i]}"
  bid_mult="${RIVAL_BID_MULT[$i]}"
  price_margin="${RIVAL_PRICE_MARGIN[$i]}"
  echo "      $slug: bid-multiplier=$bid_mult price-margin=$price_margin"
  ( cd "$SPICERUSH_DIR/playbot" && go run ./cmd/bot --server "$SERVER" --api-key "$key" \
      --bid-multiplier "$bid_mult" --price-margin "$price_margin" ) \
    > "$RUN_DIR/bot-${slug}.log" 2>&1 &
  PIDS+=("$!")
done

sleep 3 # let every bot identify via /teams/me before the auction opens

echo "[4/6] Creating and publishing a practice game ($PLAYING_TICKS ticks)..."
init_resp="$(curl -sf -X POST "$SERVER/admin/game/init" \
  -H "X-Admin-Secret: $ADMIN_SECRET" \
  -H "Content-Type: application/json" \
  -d "{
    \"name\": \"Practice match\",
    \"tickIntervalMs\": $TICK_INTERVAL_MS,
    \"playingTicks\": $PLAYING_TICKS,
    \"auctionRoundDurationSeconds\": 3,
    \"startingBalance\": 100000,
    \"participatingTeamIds\": $roster_json,
    \"mapId\": null
  }")"
game_id="$(echo "$init_resp" | jq -r '.gameId')"
if [[ -z "$game_id" || "$game_id" == "null" ]]; then
  echo "Game init failed: $init_resp" >&2
  exit 1
fi
curl -sf -X POST "$SERVER/admin/game/$game_id/publish" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null
echo "      Game $game_id published, LOBBY open."

sleep 3 # let bots connect to /stream before the auction starts

echo "[5/6] Starting the auction..."
curl -sf -X POST "$SERVER/admin/game/$game_id/start-auction" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null

echo
echo "Match running. Logs: $RUN_DIR/*.log"
echo "Watch it live: $SERVER/player/index.html or $SERVER/admin/dashboard.html"
echo "Waiting for the match to finish (Ctrl+C to stop early and skip the summary)..."

echo "[6/6] Waiting for phase FINISHED..."
# Generous ceiling: auction rounds (variable) + PLAYING ticks + margin.
max_wait_s=$(( 60 + PLAYING_TICKS * TICK_INTERVAL_MS / 1000 + 30 ))
finished=false
for ((waited = 0; waited < max_wait_s; waited += 3)); do
  phase="$(curl -sf "$SERVER/game/state" -H "X-Admin-Secret: $ADMIN_SECRET" 2>/dev/null | jq -r '.phase // empty')"
  if [[ "$phase" == "FINISHED" ]]; then
    finished=true
    break
  fi
  sleep 3
done

if [[ "$finished" != true ]]; then
  echo "Match did not reach FINISHED within ${max_wait_s}s (still in '$phase') — leaving it running, check manually." >&2
  echo "Press Ctrl+C to stop."
  wait
  exit 0
fi

leaderboard="$(curl -sf "$SERVER/leaderboard" -H "X-Api-Key: $ALPHA_KEY")"
summary_file="$RUN_DIR/results/$(date +%Y%m%d-%H%M%S).json"
echo "$leaderboard" | jq "." > "$summary_file"

echo
echo "=== Final leaderboard ==="
echo "$leaderboard" | jq -r '
  sort_by(-.score) | to_entries[] |
  "\(.key + 1)\t\(.value.teamName)\tscore: \(.value.score)\tbalance: \(.value.balance)\trevenue: \(.value.totalRevenue)"
' | column -t -s $'\t'
echo
echo "Saved: $summary_file"
