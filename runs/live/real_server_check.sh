#!/usr/bin/env bash
# Build + start the upstream game server (local profile), then run bot.training.real_check against it.
set -euxo pipefail
exec 2>&1
PORT=${PORT:-18080}  # Colab already listens on 8080
REPO=${REPO:-$PWD}
W=${WORK:-/tmp/real-check}; mkdir -p "$W"; cd "$W"
# JDK 25 (Temurin) from GitHub releases, Maven 3.9.9 from Maven Central; no apt.
URL=$(curl -fsS https://api.github.com/repos/adoptium/temurin25-binaries/releases/latest \
  | grep -o 'https://[^"]*jdk_x64_linux_hotspot[^"]*\.tar\.gz' | head -1 || true)
[ -n "$URL" ] || URL="https://api.adoptium.net/v3/binary/latest/25/ga/linux/x64/jdk/hotspot/normal/eclipse"
curl -fsSL "$URL" -o jdk.tgz && mkdir -p jdk && tar xzf jdk.tgz -C jdk --strip-components=1
curl -fsSL https://repo1.maven.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.tar.gz -o mvn.tgz \
  && mkdir -p mvn && tar xzf mvn.tgz -C mvn --strip-components=1
export JAVA_HOME=$W/jdk PATH=$W/jdk/bin:$W/mvn/bin:$PATH
java -version; mvn -version
[ -d SpiceRush ] || git clone -q https://github.com/lmarsanu/SpiceRush
if ! (cd SpiceRush/game-server && mvn -B -q -DskipTests package > "$W/mvn.log" 2>&1); then
  tail -50 "$W/mvn.log"; exit 1
fi
nohup java -jar SpiceRush/game-server/target/retail-sim-0.0.1-SNAPSHOT.jar --spring.profiles.active=local --server.port=$PORT > "$W/server.log" 2>&1 &
ok=0
for i in $(seq 1 90); do curl -sf http://localhost:$PORT/health >/dev/null && { ok=1; break; }; sleep 2; done
[ $ok = 1 ] || { tail -50 "$W/server.log"; exit 1; }
cd "$REPO"
python -m bot.training.real_check --base-url http://localhost:$PORT --out runs/live || { tail -50 "$W/server.log"; exit 1; }
