#!/usr/bin/env bash
# Starts the SpiceRush server, our bot (Team Alpha), N reference bots as
# rivals, then creates+publishes a short practice game and starts the
# auction. Everything logs to scripts/.run/*.log. Ctrl+C stops all of it.
#
# Usage: scripts/run-match.sh [num_rivals]   (default 3, max 7)
set -euo pipefail
set -m # job control: each background job gets its own process group, so
       # cleanup can kill the group (mvn/go run fork a child JVM/binary that
       # ignores a signal sent to just the wrapper's PID)

NUM_RIVALS="${1:-3}"
if (( NUM_RIVALS < 0 || NUM_RIVALS > 7 )); then
  echo "num_rivals must be between 0 and 7" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SPICERUSH_DIR="$(cd "$ROOT/../SpiceRush" && pwd)"
RUN_DIR="$ROOT/scripts/.run"
mkdir -p "$RUN_DIR"

SERVER="http://localhost:8080"
ADMIN_SECRET="changeme-local"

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
ALPHA_KEY="alpha-key-0000000100000000000000"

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

echo "[1/5] Starting game server..."
( cd "$SPICERUSH_DIR/game-server" && mvn -q spring-boot:run "-Dspring-boot.run.profiles=local" ) \
  > "$RUN_DIR/server.log" 2>&1 &
PIDS+=("$!")

echo "      Waiting for $SERVER to come up..."
for _ in $(seq 1 60); do
  if curl -sf "$SERVER/admin/lobby" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "[2/5] Looking up seeded team IDs..."
TEAMS_JSON="$(curl -sf "$SERVER/admin/teams" -H "X-Admin-Secret: $ADMIN_SECRET")"
alpha_id="$(echo "$TEAMS_JSON" | jq -r '.[] | select(.name=="Team Alpha") | .id')"
participating=("$alpha_id")
for ((i = 0; i < NUM_RIVALS; i++)); do
  name="${RIVAL_NAMES[$i]}"
  id="$(echo "$TEAMS_JSON" | jq -r --arg n "$name" '.[] | select(.name==$n) | .id')"
  participating+=("$id")
done
roster_json="$(printf '%s\n' "${participating[@]}" | jq -s 'map(tonumber)')"
echo "      Participating team IDs: $roster_json"

echo "[3/5] Starting our bot (Team Alpha) + $NUM_RIVALS reference bot(s)..."
( cd "$ROOT/bot" && go run ./cmd/bot --server "$SERVER" --api-key "$ALPHA_KEY" ) \
  > "$RUN_DIR/bot-alpha.log" 2>&1 &
PIDS+=("$!")

for ((i = 0; i < NUM_RIVALS; i++)); do
  key="${RIVAL_KEYS[$i]}"
  slug="${RIVAL_SLUGS[$i]}"
  ( cd "$SPICERUSH_DIR/playbot" && go run ./cmd/bot --server "$SERVER" --api-key "$key" ) \
    > "$RUN_DIR/bot-${slug}.log" 2>&1 &
  PIDS+=("$!")
done

sleep 3 # let every bot identify via /teams/me before the auction opens

echo "[4/5] Creating and publishing a short practice game..."
init_resp="$(curl -sf -X POST "$SERVER/admin/game/init" \
  -H "X-Admin-Secret: $ADMIN_SECRET" \
  -H "Content-Type: application/json" \
  -d "{
    \"name\": \"Practice match\",
    \"tickIntervalMs\": 500,
    \"playingTicks\": 200,
    \"auctionRoundDurationSeconds\": 3,
    \"startingBalance\": 100000,
    \"participatingTeamIds\": $roster_json,
    \"mapId\": null
  }")"
game_id="$(echo "$init_resp" | jq -r '.gameId')"
curl -sf -X POST "$SERVER/admin/game/$game_id/publish" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null
echo "      Game $game_id published, LOBBY open."

sleep 3 # let bots connect to /stream before the auction starts

echo "[5/5] Starting the auction..."
curl -sf -X POST "$SERVER/admin/game/$game_id/start-auction" -H "X-Admin-Secret: $ADMIN_SECRET" > /dev/null

echo
echo "Match running. Logs: $RUN_DIR/*.log"
echo "Watch it live: $SERVER/player/index.html or $SERVER/admin/dashboard.html"
echo "Press Ctrl+C to stop everything."
wait
