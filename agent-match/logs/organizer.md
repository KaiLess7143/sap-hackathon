# Organizer log

### 11:38:26  POST /admin/map/upload

> **Why:** Upload the small 2-zone Twin Dunes map so LLM agents get a short, readable game.

```bash
curl -X POST http://localhost:8080/admin/map/upload -H "X-Admin-Secret: changeme-local" -F "file=@twin-dunes.zip"
```

Server replied:

```json
{"mapId":2,"name":"Twin Dunes"}
```

### 11:38:26  POST /admin/game/init

> **Why:** Create a 2-team duel (Alpha vs Beta): 60s sequential auction rounds, 30s ticks x 16 so LLM agents can react; contracts up to 25% of game = 4 ticks.

```bash
curl -X POST http://localhost:8080/admin/game/init -H "X-Admin-Secret: changeme-local" -H 'Content-Type: application/json' -d '{"name":"Agent duel","tickIntervalMs":30000,"playingTicks":16,"auctionRoundDurationSeconds":60,"startingBalance":100000,"participatingTeamIds":[1,2],"mapId":2,"maxContractDurationFraction":0.25}'
```

Server replied **HTTP 200**:

```json
{
    "gameId": 1
}
```

### 11:38:29  POST /admin/game/1/publish

> **Why:** Publish game 1: selects map + roster and opens a fresh LOBBY for the two agents.

```bash
curl -X POST http://localhost:8080/admin/game/1/publish -H "X-Admin-Secret: changeme-local"
```

Server replied **HTTP 200**:

```json

```

### 11:38:49  GET /stream (SSE, up to 4s)

> **Why:** smoke test

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: spectator00000000000000000000000"
```

Server pushed 3 event(s):

```text
[11:38:40] event: tick
{
  "tick": 0,
  "phase": "LOBBY",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 0,
      "balance": 0,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 0,
      "balance": 0,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:38:40] event: market
{
  "stores": []
}
[11:38:40] event: contracts
{
  "contracts": []
}
```

### 11:39:33  POST /admin/game/1/start-auction

> **Why:** Both Alpha and Beta have identified (active=true) in the lobby; start the auction. Each team receives 100,000 cash and round 1 opens immediately.

```bash
curl -X POST http://localhost:8080/admin/game/1/start-auction -H "X-Admin-Secret: changeme-local"
```

Server replied **HTTP 200**:

```json

```

### 11:52:42  GET /leaderboard

> **Why:** Game over: read the frozen final leaderboard.

```bash
curl -X GET http://localhost:8080/leaderboard -H "X-Admin-Secret: changeme-local"
```

Server replied **HTTP 401**:

```json
{
    "error": "Invalid or missing API key"
}
```
