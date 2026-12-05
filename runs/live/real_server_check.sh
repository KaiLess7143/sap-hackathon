#!/usr/bin/env bash
# Build + start the upstream game server (local profile), then run bot.training.real_check against it.
set -euo pipefail
REPO=${REPO:-$PWD}
W=${WORK:-/tmp/real-check}; mkdir -p "$W"; cd "$W"
if ! command -v java >/dev/null || ! java -version 2>&1 | grep -q '"25'; then
  URL=$(curl -s https://api.github.com/repos/adoptium/temurin25-binaries/releases/latest \
    | grep -o 'https://[^"]*jdk_x64_linux_hotspot[^"]*\.tar\.gz' | head -1)
  curl -sL "$URL" | tar xz -C "$W"
  export JAVA_HOME=$(ls -d "$W"/jdk-25*); export PATH=$JAVA_HOME/bin:$PATH
fi
command -v mvn >/dev/null || { apt-get update -qq; apt-get install -y -qq maven; }
[ -d SpiceRush ] || git clone -q https://github.com/lmarsanu/SpiceRush
(cd SpiceRush/game-server && mvn -q -DskipTests package)
nohup java -jar SpiceRush/game-server/target/retail-sim-0.0.1-SNAPSHOT.jar --spring.profiles.active=local > "$W/server.log" 2>&1 &
for i in $(seq 1 90); do curl -sf http://localhost:8080/health >/dev/null && break; sleep 2; done
curl -sf http://localhost:8080/health
cd "$REPO"
python -m bot.training.real_check --base-url http://localhost:8080 --out runs/live
