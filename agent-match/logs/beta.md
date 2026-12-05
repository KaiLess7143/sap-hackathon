
### 11:39:28  GET /teams/me

> **Why:** Identify as Team Beta before the auction

```bash
curl -X GET http://localhost:8080/teams/me -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
{
    "balance": 0,
    "displayName": "Team Beta",
    "teamName": "Team Beta"
}
```

### 11:39:28  GET /game/state

> **Why:** Study map: zones, stores, populations

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
{
    "phase": "LOBBY",
    "gameName": "Agent duel",
    "mapId": 2,
    "auctionSettings": {
        "startingBalance": 100000,
        "roundDurationSeconds": 60,
        "pollIntervalMs": 250,
        "bidCooldownMs": 500,
        "maxStoresPerTeam": 2,
        "minBid": 1,
        "maxBid": 1000000
    },
    "teamDisplayNames": {
        "Team Alpha": "Team Alpha",
        "Team Beta": "Team Beta"
    },
    "lobbyTeams": [
        {
            "name": "Team Alpha",
            "displayName": "Team Alpha",
            "connected": true
        },
        {
            "name": "Team Beta",
            "displayName": "Team Beta",
            "connected": false
        }
    ],
    "tick": 0,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 26,
            "name": "Northwind Depot",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 27,
            "name": "Crossroads Bazaar",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        }
    ],
    "zones": [
        {
            "id": 9,
            "name": "North Dunes",
            "population": 400,
            "storeIds": [
                25,
                26,
                27
            ]
        },
        {
            "id": 10,
            "name": "South Dunes",
            "population": 300,
            "storeIds": [
                27,
                28,
                29
            ]
        }
    ]
}
```

### 11:39:28  GET /suppliers

> **Why:** Study supplier prices and capacity to value stores

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 0,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 0,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 0,
        "activeTeams": null
    }
]
```

## Beta note (lobby)
Map: North 400 pop (25,26,27), South 300 (27,28,29); Crossroads 27 spans both. Reservation ~3x20.33=61, cost 18 at Cheap Drill, so profit-maximising price is ~(61+18)/2 = 39-40. A store sharing a zone with one rival earns ~2-3k/tick margin, ~30k over the game; I will cap bids around 12-15k per store to keep margin of safety.

### 11:40:08  GET /stream (SSE, up to 20s)

> **Why:** Lobby: identified, waiting for auction start

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 7 event(s):

```text
[11:39:38] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:39:38] event: auction
{
  "roundId": 1,
  "storeName": "North Gate Post",
  "shelfCapacity": 300,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463633554,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
[11:39:38] event: market
{
  "stores": []
}
[11:39:38] event: contracts
{
  "contracts": []
}
[11:39:38] event: heartbeat
{}
[11:39:53] event: heartbeat
{}
[11:39:57] event: auction
{
  "roundId": 1,
  "storeName": "North Gate Post",
  "shelfCapacity": 300,
  "currentHighBid": 4000,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463633554,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
```

### 11:40:11  POST /auction/bid

> **Why:** North Gate Post (North, shelf 300): Alpha at 4000; I value a North store ~25k+, so 5000 is cheap - bid.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"roundId":1,"amount":5000}'
```

Server replied **HTTP 200**:

```json

```

### 11:40:23  GET /stream (SSE, up to 8s)

> **Why:** Watching round 1 after my 5000 bid

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:40:13] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:40:13] event: auction
{
  "roundId": 1,
  "storeName": "North Gate Post",
  "shelfCapacity": 300,
  "currentHighBid": 5000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463633554,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
[11:40:13] event: market
{
  "stores": []
}
[11:40:13] event: contracts
{
  "contracts": []
}
```

### 11:40:33  GET /stream (SSE, up to 8s)

> **Why:** Leading North Gate Post at 5000, watching for counter-bid

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:40:25] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:40:25] event: auction
{
  "roundId": 1,
  "storeName": "North Gate Post",
  "shelfCapacity": 300,
  "currentHighBid": 5000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463633554,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
[11:40:25] event: market
{
  "stores": []
}
[11:40:25] event: contracts
{
  "contracts": []
}
[11:40:26] event: auction
{
  "roundId": 1,
  "storeName": "North Gate Post",
  "shelfCapacity": 300,
  "currentHighBid": 7000,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463633554,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
```

### 11:40:51  GET /stream (SSE, up to 8s)

> **Why:** Round 1 ended with Alpha at 7000 (I was too slow to counter); watching next round

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:40:36] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:40:36] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": null
}
[11:40:36] event: market
{
  "stores": []
}
[11:40:36] event: contracts
{
  "contracts": []
}
[11:40:38] event: heartbeat
{}
```

### 11:40:54  POST /auction/bid

> **Why:** Crossroads Bazaar spans both zones (700 pop reach), shelf 400: best store on map. Opening at 8000; my ceiling ~18k.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"roundId":2,"amount":8000}'
```

Server replied **HTTP 200**:

```json

```

### 11:41:05  GET /stream (SSE, up to 6s)

> **Why:** Watching Crossroads after 8000 bid

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:40:54] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:40:54] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 8000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": null
}
[11:40:54] event: market
{
  "stores": []
}
[11:40:54] event: contracts
{
  "contracts": []
}
[11:40:54] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 8000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": null
}
```

### 11:41:21  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 2 (ceiling 18000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:41:12] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:41:12] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 12000,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": null
}
[11:41:12] event: market
{
  "stores": []
}
[11:41:12] event: contracts
{
  "contracts": []
}
```

### 11:41:22  POST /auction/bid

> **Why:** Round 2: rival leads at 12000, still below my ceiling 18000 for this store, raising to 13000

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"roundId":2,"amount":13000}'
```

Server replied **HTTP 200**:

```json

```

### 11:41:32  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 2 (ceiling 18000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:41:22] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:41:22] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 13000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": null
}
[11:41:22] event: market
{
  "stores": []
}
[11:41:22] event: contracts
{
  "contracts": []
}
[11:41:23] event: heartbeat
{}
```

### 11:41:38  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 2 (ceiling 18000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:41:32] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100000,
      "balance": 100000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:41:32] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 13000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": null
}
[11:41:32] event: market
{
  "stores": []
}
[11:41:32] event: contracts
{
  "contracts": []
}
[11:41:34] event: auction
{
  "roundId": 2,
  "storeName": "Crossroads Bazaar",
  "shelfCapacity": 400,
  "currentHighBid": 13000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463693867,
  "restricted": false,
  "status": "CLOSED",
  "zoneNames": [
    "North Dunes",
    "South Dunes"
  ],
  "winOutcome": "HIGH_BIDDER"
}
[11:41:34] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
```

### 11:41:41  PUT /stores/27/pricing

> **Why:** Won Crossroads at 13000. Pricing at 38: profit-max is (61+18)/2~39.5, slightly under to win price-rating vs rivals.

```bash
curl -X PUT http://localhost:8080/stores/27/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":38}'
```

Server replied **HTTP 200**:

```json

```

### 11:41:50  GET /stream (SSE, up to 4s)

> **Why:** Next round

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:41:41] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87000,
      "balance": 87000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:41:41] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:41:41] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:41:41] event: contracts
{
  "contracts": []
}
```

### 11:41:55  POST /auction/bid

> **Why:** South Rim Post (South only, shelf 300). Adds South share next to my Crossroads; worth less to me than to Alpha, ceiling 10k. Opening 3000.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"roundId":3,"amount":3000}'
```

Server replied **HTTP 400**:

```json
{
    "code": "BID_TOO_LOW",
    "error": "Bid must exceed current high bid of 5000"
}
```

### 11:42:04  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 3 (ceiling 10000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:41:55] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87000,
      "balance": 87000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:41:55] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 5000,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:41:55] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:41:55] event: contracts
{
  "contracts": []
}
```

### 11:42:04  POST /auction/bid

> **Why:** Round 3: rival leads at 5000, still below my ceiling 10000 for this store, raising to 6000

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"roundId":3,"amount":6000}'
```

Server replied **HTTP 200**:

```json

```

### 11:42:17  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 3 (ceiling 10000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:42:04] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87000,
      "balance": 87000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:42:04] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 6000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:42:04] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:04] event: contracts
{
  "contracts": []
}
[11:42:04] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 6000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:42:08] event: heartbeat
{}
```

### 11:42:23  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 3 (ceiling 10000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:42:17] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87000,
      "balance": 87000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:42:17] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 6000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:42:17] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:17] event: contracts
{
  "contracts": []
}
```

### 11:42:32  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 3 (ceiling 10000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:42:23] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87000,
      "balance": 87000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:42:23] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 6000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:42:23] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:23] event: contracts
{
  "contracts": []
}
```

### 11:42:38  GET /stream (SSE, up to 4s)

> **Why:** Auction watch round 3 (ceiling 10000)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:42:32] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87000,
      "balance": 87000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:42:32] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 6000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:42:32] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:32] event: contracts
{
  "contracts": []
}
[11:42:34] event: auction
{
  "roundId": 3,
  "storeName": "South Rim Post",
  "shelfCapacity": 300,
  "currentHighBid": 6000,
  "currentLeader": "Team Beta",
  "endsAtEpochMs": 1796463754065,
  "restricted": false,
  "status": "CLOSED",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": "HIGH_BIDDER"
}
[11:42:34] event: auction
{
  "roundId": 4,
  "storeName": "Southwell Market",
  "shelfCapacity": 250,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463814324,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
```

### 11:42:42  PUT /stores/29/pricing

> **Why:** Won South Rim Post at 6000; price 38 same as Crossroads (near profit-max 39.5).

```bash
curl -X PUT http://localhost:8080/stores/29/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":38}'
```

Server replied **HTTP 200**:

```json

```

## Beta note (auction)
Lost North Gate to Alpha at 7000 (slow). Won Crossroads Bazaar (both zones, shelf 400) for 13000 and South Rim Post (South, shelf 300) for 6000: 19k total, 81k cash left for stock. Both priced 38, near the profit-max ~39.5.

### 11:43:08  GET /stream (SSE, up to 20s)

> **Why:** Auction done for me (2 stores); watching rest

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:42:42] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:42:42] event: auction
{
  "roundId": 4,
  "storeName": "Southwell Market",
  "shelfCapacity": 250,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463814324,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:42:42] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:42] event: contracts
{
  "contracts": []
}
[11:42:53] event: heartbeat
{}
[11:42:58] event: auction
{
  "roundId": 4,
  "storeName": "Southwell Market",
  "shelfCapacity": 250,
  "currentHighBid": 100,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463814324,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
```

### 11:43:53  GET /stream (SSE, up to 20s)

> **Why:** Waiting for auction to finish and PLAYING to start

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 8 event(s):

```text
[11:43:18] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93000,
      "balance": 93000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:43:18] event: auction
{
  "roundId": 4,
  "storeName": "Southwell Market",
  "shelfCapacity": 250,
  "currentHighBid": 100,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463814324,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": null
}
[11:43:18] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:43:18] event: contracts
{
  "contracts": []
}
[11:43:23] event: heartbeat
{}
[11:43:34] event: auction
{
  "roundId": 4,
  "storeName": "Southwell Market",
  "shelfCapacity": 250,
  "currentHighBid": 100,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463814324,
  "restricted": false,
  "status": "CLOSED",
  "zoneNames": [
    "South Dunes"
  ],
  "winOutcome": "HIGH_BIDDER"
}
[11:43:34] event: auction
{
  "roundId": 5,
  "storeName": "Northwind Depot",
  "shelfCapacity": 250,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463874571,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
[11:43:38] event: heartbeat
{}
```

### 11:44:23  GET /stream (SSE, up to 20s)

> **Why:** Waiting for auction to finish and PLAYING to start

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:43:53] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 92900,
      "balance": 92900,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:43:53] event: auction
{
  "roundId": 5,
  "storeName": "Northwind Depot",
  "shelfCapacity": 250,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463874571,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
[11:43:53] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:43:53] event: contracts
{
  "contracts": []
}
[11:44:08] event: heartbeat
{}
```

### 11:44:53  GET /stream (SSE, up to 20s)

> **Why:** Waiting for auction to finish and PLAYING to start

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:44:23] event: tick
{
  "tick": 0,
  "phase": "AUCTION",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 92900,
      "balance": 92900,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:44:23] event: auction
{
  "roundId": 5,
  "storeName": "Northwind Depot",
  "shelfCapacity": 250,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463874571,
  "restricted": false,
  "status": "OPEN",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": null
}
[11:44:23] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:44:23] event: contracts
{
  "contracts": []
}
[11:44:34] event: auction
{
  "roundId": 5,
  "storeName": "Northwind Depot",
  "shelfCapacity": 250,
  "currentHighBid": 0,
  "currentLeader": null,
  "endsAtEpochMs": 1796463874571,
  "restricted": false,
  "status": "CLOSED",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": "NO_BIDS"
}
[11:44:38] event: heartbeat
{}
```

### 11:45:03  GET /stream (SSE, up to 20s)

> **Why:** Waiting for auction to finish and PLAYING to start

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:44:53] event: tick
{
  "tick": 0,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 92900,
      "balance": 92900,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:44:53] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 3.0,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:44:53] event: contracts
{
  "contracts": []
}
[11:45:03] event: tick
{
  "tick": 1,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 89708,
      "balance": 76940,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:45:27  POST /contracts

> **Why:** Tick 1: Crossroads expects ~300 customers (200 N + 100 S) -> ~170 willing/tick at 38. Mid Drill (cap 350) at list 20 avoids fighting Alpha for Cheap Drill's 250; 4 ticks x170 = 13600.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":27,"quantityPerTick":170,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:45:27  POST /contracts

> **Why:** Tick 1: South Rim shares South with 2 stores (~100 customers) -> ~60 willing/tick at 38. Cheap Drill at 19 (1 over list for priority), 4 ticks x60 = 4560.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":29,"quantityPerTick":60,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:45:27  GET /contracts

> **Why:** Check contract status

```bash
curl -X GET http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 405**:

```json
{
    "timestamp": "2026-12-05T09:45:27.154Z",
    "status": 405,
    "error": "Method Not Allowed",
    "path": "/contracts"
}
```

### 11:45:31  GET /suppliers

> **Why:** Check supplier usage after my orders

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 210,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 0,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 0,
        "activeTeams": null
    }
]
```

### 11:45:31  GET /game/state

> **Why:** View market (stores, pricing incl. Alpha)

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
{
    "phase": "PLAYING",
    "gameName": "Agent duel",
    "mapId": 2,
    "auctionSettings": {
        "startingBalance": 100000,
        "roundDurationSeconds": 60,
        "pollIntervalMs": 250,
        "bidCooldownMs": 500,
        "maxStoresPerTeam": 2,
        "minBid": 1,
        "maxBid": 1000000
    },
    "teamDisplayNames": {
        "Team Alpha": "Team Alpha",
        "Team Beta": "Team Beta"
    },
    "tick": 1,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 2.96,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 26,
            "name": "Northwind Depot",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 27,
            "name": "Crossroads Bazaar",
            "rating": 2.96,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 38
                }
            ],
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.96,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.96,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 38
                }
            ],
            "financials": null
        }
    ],
    "zones": [
        {
            "id": 9,
            "name": "North Dunes",
            "population": 400,
            "storeIds": [
                25,
                26,
                27
            ]
        },
        {
            "id": 10,
            "name": "South Dunes",
            "population": 300,
            "storeIds": [
                27,
                28,
                29
            ]
        }
    ]
}
```

### 11:45:33  GET /stream (SSE, up to 20s)

> **Why:** Waiting for auction to finish and PLAYING to start

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:45:04] event: tick
{
  "tick": 1,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 89708,
      "balance": 76940,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81000,
      "balance": 81000,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:45:04] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.96,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.96,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:45:04] event: contracts
{
  "contracts": []
}
[11:45:08] event: heartbeat
{}
[11:45:23] event: heartbeat
{}
```

### 11:46:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 1 orders placed (170 Mid->Crossroads, 60 Cheap->South Rim); waiting for tick 2

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:45:35] event: tick
{
  "tick": 2,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 93696,
      "balance": 83400,
      "totalRevenue": 6460,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 77368,
      "balance": 62840,
      "totalRevenue": 0,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:45:35] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.92,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.92,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:45:35] event: contracts
{
  "contracts": [
    {
      "contractId": 3,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 170,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 2,
      "endTick": 5,
      "status": "ACTIVE"
    },
    {
      "contractId": 4,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 5,
      "status": "QUEUED"
    }
  ]
}
[11:45:38] event: heartbeat
{}
[11:45:53] event: heartbeat
{}
[11:46:03] event: tick
{
  "tick": 3,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 95016,
      "balance": 76458,
      "totalRevenue": 12958,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81108,
      "balance": 69300,
      "totalRevenue": 6460,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:46:08  GET /suppliers

> **Why:** Tick 3 check suppliers: my Cheap Drill order is still QUEUED

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 210,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 330,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 0,
        "activeTeams": null
    }
]
```

### 11:46:09  GET /game/state

> **Why:** Tick 3 check Alpha pricing and ratings

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
{
    "phase": "PLAYING",
    "gameName": "Agent duel",
    "mapId": 2,
    "auctionSettings": {
        "startingBalance": 100000,
        "roundDurationSeconds": 60,
        "pollIntervalMs": 250,
        "bidCooldownMs": 500,
        "maxStoresPerTeam": 2,
        "minBid": 1,
        "maxBid": 1000000
    },
    "teamDisplayNames": {
        "Team Alpha": "Team Alpha",
        "Team Beta": "Team Beta"
    },
    "tick": 3,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 2.968,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 26,
            "name": "Northwind Depot",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 27,
            "name": "Crossroads Bazaar",
            "rating": 2.924,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 38
                }
            ],
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.968,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.88,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 38
                }
            ],
            "financials": null
        }
    ],
    "zones": [
        {
            "id": 9,
            "name": "North Dunes",
            "population": 400,
            "storeIds": [
                25,
                26,
                27
            ]
        },
        {
            "id": 10,
            "name": "South Dunes",
            "population": 300,
            "storeIds": [
                27,
                28,
                29
            ]
        }
    ]
}
```

### 11:46:21  DELETE /contracts/4

> **Why:** Cheap Drill full (210/250 taken by Alpha's higher offers); my 60-unit order still QUEUED and losing deliveries. Cancel (lose 20% of 4560) and source elsewhere.

```bash
curl -X DELETE http://localhost:8080/contracts/4 -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:46:21  POST /contracts

> **Why:** South Rim never stocked (rating 2.88, falling). Deep Drill has 600 free at 23: 60/tick x4 = 5520, effective ~30.7/unit vs sale 38. Thin but stops stockout penalty.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":10,"storeId":29,"quantityPerTick":60,"offeredPrice":23,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:46:21  PUT /stores/27/pricing

> **Why:** Crossroads sold out all 170 at 38 in tick 2; supply-limited so lift price to 41 for margin.

```bash
curl -X PUT http://localhost:8080/stores/27/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":41}'
```

Server replied **HTTP 200**:

```json

```

### 11:46:21  POST /contracts

> **Why:** Mid Drill has 20 left: top up Crossroads by 20/tick at 20 (cheaper than Deep).

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":27,"quantityPerTick":20,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

## Beta note (tick 3)
Crossroads sold out its 170 units at 38, so it is supply-limited; raised to 41. Lost the Cheap Drill race to Alpha (queued order cancelled), so South Rim now draws 60/tick from Deep Drill at 23 and Crossroads gets +20 from Mid. Contracts deliver 3 of 4 paid ticks, so effective unit cost is ~4/3 of list.

### 11:46:33  GET /stream (SSE, up to 40s)

> **Why:** Waiting for tick 4 after restocking

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 4 event(s):

```text
[11:46:25] event: tick
{
  "tick": 3,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 95016,
      "balance": 76458,
      "totalRevenue": 12958,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 79684,
      "balance": 65828,
      "totalRevenue": 6460,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:46:25] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.924,
      "shelfCapacity": 400,
      "usedShelfSpace": 0,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 0
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.88,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:46:25] event: contracts
{
  "contracts": [
    {
      "contractId": 3,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 170,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 2,
      "endTick": 5,
      "status": "ACTIVE"
    },
    {
      "contractId": 7,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 7,
      "status": "QUEUED"
    },
    {
      "contractId": 8,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 20,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 7,
      "status": "QUEUED"
    }
  ],
  "cancelled": [
    4
  ]
}
[11:46:33] event: tick
{
  "tick": 4,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 96044,
      "balance": 82994,
      "totalRevenue": 19494,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 83405,
      "balance": 71855,
      "totalRevenue": 12487,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:46:39  GET /suppliers

> **Why:** Tick 4: my Deep and Mid top-up orders still QUEUED - check capacity

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 0,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 350,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 60,
        "activeTeams": null
    }
]
```

### 11:46:45  POST /contracts

> **Why:** Cheap Drill now 0/250 used (Alpha's contract ended). Lock 150/tick for Crossroads at 19 (4 ticks = 11400) to follow my Mid contract ending tick 5; cheapest margin source (~25/unit effective vs 41 price).

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":27,"quantityPerTick":150,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:47:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 4 orders placed; waiting tick 5

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:46:48] event: tick
{
  "tick": 4,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 96044,
      "balance": 82994,
      "totalRevenue": 19494,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 81125,
      "balance": 60455,
      "totalRevenue": 12487,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:46:48] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.9259463849419602,
      "shelfCapacity": 400,
      "usedShelfSpace": 23,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 23
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.84,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:46:48] event: contracts
{
  "contracts": [
    {
      "contractId": 3,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 170,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 2,
      "endTick": 5,
      "status": "ACTIVE"
    },
    {
      "contractId": 7,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 4,
      "endTick": 7,
      "status": "ACTIVE"
    },
    {
      "contractId": 8,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 20,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 4,
      "endTick": 7,
      "status": "ACTIVE"
    },
    {
      "contractId": 9,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 150,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 8,
      "status": "QUEUED"
    }
  ],
  "cancelled": [
    4
  ]
}
[11:46:53] event: heartbeat
{}
[11:47:03] event: tick
{
  "tick": 5,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 99676,
      "balance": 89530,
      "totalRevenue": 26030,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 83219,
      "balance": 68531,
      "totalRevenue": 20563,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:47:03  GET /suppliers

> **Why:** Tick 5 supplier check

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 150,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 180,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 60,
        "activeTeams": null
    }
]
```

### 11:47:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 5: Crossroads sold ~167 at 41 with 23 left: supply ~matches demand. Waiting tick 6 to renew South Rim feed

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:47:15] event: tick
{
  "tick": 5,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 99676,
      "balance": 89530,
      "totalRevenue": 26030,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 83219,
      "balance": 68531,
      "totalRevenue": 20563,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:47:15] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.9276765390788477,
      "shelfCapacity": 400,
      "usedShelfSpace": 67,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 67
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.8451661113755353,
      "shelfCapacity": 300,
      "usedShelfSpace": 5,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 5
        }
      ]
    }
  ]
}
[11:47:15] event: contracts
{
  "contracts": [
    {
      "contractId": 7,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 4,
      "endTick": 7,
      "status": "ACTIVE"
    },
    {
      "contractId": 8,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 20,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 4,
      "endTick": 7,
      "status": "ACTIVE"
    },
    {
      "contractId": 9,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 150,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 5,
      "endTick": 8,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    3
  ],
  "cancelled": [
    4
  ]
}
[11:47:23] event: heartbeat
{}
[11:47:33] event: tick
{
  "tick": 6,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 100620,
      "balance": 96066,
      "totalRevenue": 32566,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 88113,
      "balance": 76607,
      "totalRevenue": 28639,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:47:33  GET /suppliers

> **Why:** Tick 6 supplier check

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 150,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 20,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 60,
        "activeTeams": null
    }
]
```

### 11:47:40  POST /contracts

> **Why:** Tick 6: South Rim sells ~55/tick, Deep contract delivers last at tick 7. Cheap Drill has 100 free: 60/tick at 19 (4560) to deliver ticks 8-10, cheaper than Deep 23.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":29,"quantityPerTick":60,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:47:40  GET /game/state

> **Why:** Tick 6 ratings check

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
{
    "phase": "PLAYING",
    "gameName": "Agent duel",
    "mapId": 2,
    "auctionSettings": {
        "startingBalance": 100000,
        "roundDurationSeconds": 60,
        "pollIntervalMs": 250,
        "bidCooldownMs": 500,
        "maxStoresPerTeam": 2,
        "minBid": 1,
        "maxBid": 1000000
    },
    "teamDisplayNames": {
        "Team Alpha": "Team Alpha",
        "Team Beta": "Team Beta"
    },
    "tick": 6,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 2.9852627055433003,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 26,
            "name": "Northwind Depot",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 27,
            "name": "Crossroads Bazaar",
            "rating": 2.929406693215735,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 41
                }
            ],
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.984076822798543,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.850332222751071,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 38
                }
            ],
            "financials": null
        }
    ],
    "zones": [
        {
            "id": 9,
            "name": "North Dunes",
            "population": 400,
            "storeIds": [
                25,
                26,
                27
            ]
        },
        {
            "id": 10,
            "name": "South Dunes",
            "population": 300,
            "storeIds": [
                27,
                28,
                29
            ]
        }
    ]
}
```

## Beta note (tick 6)
Contracts deliver at t+2..t+4 when submitted at t, so I renew one tick before the old one's last delivery. Crossroads sells ~150/tick at 41 (67 left over), so no extra top-up; South Rim renewed from Cheap Drill at 19. Ratings slip slowly (2.93/2.85), Alpha's prices hidden.

### 11:48:03  GET /stream (SSE, up to 40s)

> **Why:** Waiting tick 7 to renew Crossroads Cheap feed

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:47:45] event: tick
{
  "tick": 6,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 98036,
      "balance": 83146,
      "totalRevenue": 32566,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 87201,
      "balance": 72047,
      "totalRevenue": 28639,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:47:45] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.929406693215735,
      "shelfCapacity": 400,
      "usedShelfSpace": 91,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 91
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.850332222751071,
      "shelfCapacity": 300,
      "usedShelfSpace": 10,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 10
        }
      ]
    }
  ]
}
[11:47:45] event: contracts
{
  "contracts": [
    {
      "contractId": 7,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 4,
      "endTick": 7,
      "status": "ACTIVE"
    },
    {
      "contractId": 8,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 20,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 4,
      "endTick": 7,
      "status": "ACTIVE"
    },
    {
      "contractId": 9,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 150,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 5,
      "endTick": 8,
      "status": "ACTIVE"
    },
    {
      "contractId": 10,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 10,
      "status": "QUEUED"
    }
  ],
  "expired": [
    3
  ],
  "cancelled": [
    4
  ]
}
[11:47:53] event: heartbeat
{}
[11:48:03] event: tick
{
  "tick": 7,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 101476,
      "balance": 89682,
      "totalRevenue": 39102,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 90671,
      "balance": 80123,
      "totalRevenue": 36715,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:48:03  GET /suppliers

> **Why:** Tick 7 supplier check

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 210,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 0,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 0,
        "activeTeams": null
    }
]
```

### 11:48:09  POST /contracts

> **Why:** Tick 7: Crossroads sells ~146/tick at 41 and holds 91 buffer; Cheap feed's last delivery is tick 8. Mid Drill idle (0/350): 130/tick at 20 (10400) for ticks 9-11, sized below demand to drain the buffer.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":27,"quantityPerTick":130,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:48:33  GET /stream (SSE, up to 40s)

> **Why:** Feeds covered through tick 10/11; waiting tick 8

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:48:13] event: tick
{
  "tick": 7,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 98756,
      "balance": 86418,
      "totalRevenue": 39102,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 88591,
      "balance": 69723,
      "totalRevenue": 36715,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:48:13] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.9311368473526227,
      "shelfCapacity": 400,
      "usedShelfSpace": 115,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 115
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.8554983341266063,
      "shelfCapacity": 300,
      "usedShelfSpace": 15,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 15
        }
      ]
    }
  ]
}
[11:48:13] event: contracts
{
  "contracts": [
    {
      "contractId": 9,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 150,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 5,
      "endTick": 8,
      "status": "ACTIVE"
    },
    {
      "contractId": 10,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 7,
      "endTick": 10,
      "status": "ACTIVE"
    },
    {
      "contractId": 13,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 130,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 11,
      "status": "QUEUED"
    }
  ],
  "expired": [
    3,
    7,
    8
  ],
  "cancelled": [
    4
  ]
}
[11:48:23] event: heartbeat
{}
[11:48:33] event: tick
{
  "tick": 8,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 100376,
      "balance": 89496,
      "totalRevenue": 42180,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 91357,
      "balance": 77799,
      "totalRevenue": 44791,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:48:37  GET /suppliers

> **Why:** Tick 8: my Mid order #13 still QUEUED - check capacity

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 60,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 300,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 0,
        "activeTeams": null
    }
]
```

### 11:48:37  GET /game/state

> **Why:** Tick 8 ratings

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
{
    "phase": "PLAYING",
    "gameName": "Agent duel",
    "mapId": 2,
    "auctionSettings": {
        "startingBalance": 100000,
        "roundDurationSeconds": 60,
        "pollIntervalMs": 250,
        "bidCooldownMs": 500,
        "maxStoresPerTeam": 2,
        "minBid": 1,
        "maxBid": 1000000
    },
    "teamDisplayNames": {
        "Team Alpha": "Team Alpha",
        "Team Beta": "Team Beta"
    },
    "tick": 8,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 2.969944842712697,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 26,
            "name": "Northwind Depot",
            "rating": 3.0,
            "owner": null,
            "pricing": null,
            "financials": null
        },
        {
            "id": 27,
            "name": "Crossroads Bazaar",
            "rating": 2.93358824035455,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 41
                }
            ],
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.9884475780832798,
            "owner": "Team Alpha",
            "pricing": null,
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.8607719435530488,
            "owner": "Team Beta",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 38
                }
            ],
            "financials": null
        }
    ],
    "zones": [
        {
            "id": 9,
            "name": "North Dunes",
            "population": 400,
            "storeIds": [
                25,
                26,
                27
            ]
        },
        {
            "id": 10,
            "name": "South Dunes",
            "population": 300,
            "storeIds": [
                27,
                28,
                29
            ]
        }
    ]
}
```

### 11:49:03  GET /stream (SSE, up to 40s)

> **Why:** Mid 300/350 used, likely incl. my 130; waiting tick 9 to renew South Rim

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:48:41] event: tick
{
  "tick": 8,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 100376,
      "balance": 89496,
      "totalRevenue": 42180,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 91357,
      "balance": 77799,
      "totalRevenue": 44791,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:48:41] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.93358824035455,
      "shelfCapacity": 400,
      "usedShelfSpace": 119,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 119
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.8607719435530488,
      "shelfCapacity": 300,
      "usedShelfSpace": 20,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 20
        }
      ]
    }
  ]
}
[11:48:41] event: contracts
{
  "contracts": [
    {
      "contractId": 10,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 7,
      "endTick": 10,
      "status": "ACTIVE"
    },
    {
      "contractId": 13,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 130,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 8,
      "endTick": 11,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9
  ],
  "cancelled": [
    4
  ]
}
[11:48:53] event: heartbeat
{}
[11:49:03] event: tick
{
  "tick": 9,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 97384,
      "balance": 85416,
      "totalRevenue": 42180,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 96266,
      "balance": 85916,
      "totalRevenue": 52908,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:49:03  GET /suppliers

> **Why:** Tick 9 supplier check

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 230,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 130,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 0,
        "activeTeams": null
    }
]
```

### 11:49:09  POST /contracts

> **Why:** Tick 9: South Rim sells ~55/tick with 20 buffer; current feed's last delivery tick 10. Cheap nearly full (230/250, Alpha back), so Mid Drill 50/tick at 20 (4000) for ticks 11-13.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":29,"quantityPerTick":50,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

## Beta note (tick 9)
Alpha had a zero-revenue tick (stocked out), Beta revenue now 52.9k vs 42.2k and net worth nearly level. Crossroads sells ~126-146/tick at 41 with ~120 buffer; South Rim renewed from Mid (Cheap is contested).

### 11:49:33  GET /stream (SSE, up to 40s)

> **Why:** Waiting tick 10 to renew Crossroads

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:49:14] event: tick
{
  "tick": 9,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 97384,
      "balance": 85416,
      "totalRevenue": 42180,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Beta",
      "score": 95466,
      "balance": 81916,
      "totalRevenue": 52908,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:49:14] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.936917345014223,
      "shelfCapacity": 400,
      "usedShelfSpace": 102,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 102
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.866565063826286,
      "shelfCapacity": 300,
      "usedShelfSpace": 25,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 25
        }
      ]
    }
  ]
}
[11:49:14] event: contracts
{
  "contracts": [
    {
      "contractId": 10,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 29,
      "quantityPerTick": 60,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 7,
      "endTick": 10,
      "status": "ACTIVE"
    },
    {
      "contractId": 13,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 130,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 8,
      "endTick": 11,
      "status": "ACTIVE"
    },
    {
      "contractId": 18,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 50,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 13,
      "status": "QUEUED"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9
  ],
  "cancelled": [
    4
  ]
}
[11:49:23] event: heartbeat
{}
[11:49:33] event: tick
{
  "tick": 10,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 99486,
      "balance": 90074,
      "totalRevenue": 61066,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 94072,
      "balance": 80824,
      "totalRevenue": 42180,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:49:33  GET /suppliers

> **Why:** Tick 10 supplier check

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 0,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 180,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 180,
        "activeTeams": null
    }
]
```

### 11:49:37  POST /contracts

> **Why:** Tick 10: Crossroads sold 147 at 41, buffer 102, Mid feed ends tick 11. Cheap Drill free (0/250): 140/tick at 19 (10640) for ticks 12-14, a bit under demand to drain buffer.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":27,"quantityPerTick":140,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:50:03  GET /stream (SSE, up to 40s)

> **Why:** Feeds set through tick 13/14; monitoring

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:49:45] event: tick
{
  "tick": 10,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 97358,
      "balance": 79434,
      "totalRevenue": 61066,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 94072,
      "balance": 80824,
      "totalRevenue": 42180,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:49:45] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.9402441174388216,
      "shelfCapacity": 400,
      "usedShelfSpace": 84,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 84
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.8723766580291845,
      "shelfCapacity": 300,
      "usedShelfSpace": 30,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 30
        }
      ]
    }
  ]
}
[11:49:45] event: contracts
{
  "contracts": [
    {
      "contractId": 13,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 27,
      "quantityPerTick": 130,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 8,
      "endTick": 11,
      "status": "ACTIVE"
    },
    {
      "contractId": 18,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 50,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 21,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 14,
      "status": "QUEUED"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9,
    10
  ],
  "cancelled": [
    4
  ]
}
[11:49:53] event: heartbeat
{}
[11:50:03] event: tick
{
  "tick": 11,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100185,
      "balance": 87671,
      "totalRevenue": 69303,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 97388,
      "balance": 86984,
      "totalRevenue": 48340,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:50:33  GET /stream (SSE, up to 40s)

> **Why:** Feeds set through tick 13/14; monitoring

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:50:03] event: tick
{
  "tick": 11,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 100185,
      "balance": 87671,
      "totalRevenue": 69303,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 97388,
      "balance": 86984,
      "totalRevenue": 48340,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:50:03] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.943237928499318,
      "shelfCapacity": 400,
      "usedShelfSpace": 65,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 65
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.8784060603941573,
      "shelfCapacity": 300,
      "usedShelfSpace": 24,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 24
        }
      ]
    }
  ]
}
[11:50:03] event: contracts
{
  "contracts": [
    {
      "contractId": 18,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 50,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 21,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 11,
      "endTick": 14,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9,
    10,
    13
  ],
  "cancelled": [
    4
  ]
}
[11:50:08] event: heartbeat
{}
[11:50:23] event: heartbeat
{}
[11:50:33] event: tick
{
  "tick": 12,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 105224,
      "balance": 95908,
      "totalRevenue": 77540,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 96840,
      "balance": 73824,
      "totalRevenue": 54500,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:50:41  GET /suppliers

> **Why:** Tick 12 supplier check for final orders

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server replied **HTTP 200**:

```json
[
    {
        "id": 8,
        "name": "Cheap Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 18,
        "capacityPerTick": 250,
        "usedCapacity": 140,
        "activeTeams": null
    },
    {
        "id": 9,
        "name": "Mid Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 20,
        "capacityPerTick": 350,
        "usedCapacity": 50,
        "activeTeams": null
    },
    {
        "id": 10,
        "name": "Deep Drill",
        "productCategory": "PRODUCE",
        "qualityTier": "STANDARD",
        "pricePerUnit": 23,
        "capacityPerTick": 600,
        "usedCapacity": 390,
        "activeTeams": null
    }
]
```

### 11:50:45  POST /contracts

> **Why:** Final Crossroads order: endTick 16, delivers 14-16. Expected buffer ~55 after tick 14, need ~290 for ticks 15-16, so 80/tick x3 = 240. Cheap has 110 free: 80 at 19 (6080), cheaper than a 3-tick order next tick.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":27,"quantityPerTick":80,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:50:45  POST /contracts

> **Why:** Final South Rim order: buffer 24, last delivery tick 13; ~50/tick demand for 14-16. Cheap has 30 left, so Mid 45/tick at 20 (3600), slightly under to finish with little stock.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":29,"quantityPerTick":45,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

## Beta note (tick 12)
Beta leads 105.2k vs 96.8k. Placed final orders ending exactly at tick 16 (Crossroads 80/tick Cheap, South Rim 45/tick Mid), sized to finish with small stock since leftovers only count at 18. No more contracts after this; only re-pricing to clear stock.

### 11:51:03  GET /stream (SSE, up to 40s)

> **Why:** Final contracts placed; monitoring stock vs demand

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:50:49] event: tick
{
  "tick": 12,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 103288,
      "balance": 86228,
      "totalRevenue": 77540,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 96840,
      "balance": 73824,
      "totalRevenue": 54500,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:50:49] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.9462317395598148,
      "shelfCapacity": 400,
      "usedShelfSpace": 56,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 56
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.88443546275913,
      "shelfCapacity": 300,
      "usedShelfSpace": 18,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 18
        }
      ]
    }
  ]
}
[11:50:49] event: contracts
{
  "contracts": [
    {
      "contractId": 18,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 50,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 21,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 11,
      "endTick": 14,
      "status": "ACTIVE"
    },
    {
      "contractId": 24,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 80,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 16,
      "status": "QUEUED"
    },
    {
      "contractId": 25,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 45,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 16,
      "status": "QUEUED"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9,
    10,
    13
  ],
  "cancelled": [
    4
  ]
}
[11:50:53] event: heartbeat
{}
[11:51:03] event: tick
{
  "tick": 13,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 107527,
      "balance": 94465,
      "totalRevenue": 85777,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 96666,
      "balance": 80412,
      "totalRevenue": 61088,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:51:33  GET /stream (SSE, up to 40s)

> **Why:** Final contracts placed; monitoring stock vs demand

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 6 event(s):

```text
[11:51:03] event: tick
{
  "tick": 13,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 107527,
      "balance": 94465,
      "totalRevenue": 85777,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 96666,
      "balance": 80412,
      "totalRevenue": 61088,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:51:03] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.9465886906214265,
      "shelfCapacity": 400,
      "usedShelfSpace": 47,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 47
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.888655105055961,
      "shelfCapacity": 300,
      "usedShelfSpace": 12,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 12
        }
      ]
    }
  ]
}
[11:51:03] event: contracts
{
  "contracts": [
    {
      "contractId": 21,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 11,
      "endTick": 14,
      "status": "ACTIVE"
    },
    {
      "contractId": 24,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 80,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 13,
      "endTick": 16,
      "status": "ACTIVE"
    },
    {
      "contractId": 25,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 45,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 13,
      "endTick": 16,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9,
    10,
    13,
    18
  ],
  "cancelled": [
    4
  ]
}
[11:51:08] event: heartbeat
{}
[11:51:23] event: heartbeat
{}
[11:51:33] event: tick
{
  "tick": 14,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 110652,
      "balance": 102702,
      "totalRevenue": 94014,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 99642,
      "balance": 87036,
      "totalRevenue": 67712,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:51:41  PUT /stores/27/pricing

> **Why:** Endgame: Crossroads has 47 + 2x80 to come = ~103/tick for ticks 15-16; demand curve (~145 at 41, D~445) clears 103 at ~47. Supply-limited, so raise to 46 for margin; rating no longer matters.

```bash
curl -X PUT http://localhost:8080/stores/27/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":46}'
```

Server replied **HTTP 200**:

```json

```

### 11:51:41  PUT /stores/29/pricing

> **Why:** Endgame: South Rim has 12 + 2x45 = ~51/tick; its curve (~55 at 38) clears 51 at ~39-40. Raise to 39.

```bash
curl -X PUT http://localhost:8080/stores/29/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":39}'
```

Server replied **HTTP 200**:

```json

```

### 11:52:03  GET /stream (SSE, up to 40s)

> **Why:** Endgame prices 46/39 set; waiting tick 15

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:51:43] event: tick
{
  "tick": 14,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 110652,
      "balance": 102702,
      "totalRevenue": 94014,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 99642,
      "balance": 87036,
      "totalRevenue": 67712,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:51:43] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.946936241297141,
      "shelfCapacity": 400,
      "usedShelfSpace": 118,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 118
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.8928747473527916,
      "shelfCapacity": 300,
      "usedShelfSpace": 1,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 1
        }
      ]
    }
  ]
}
[11:51:43] event: contracts
{
  "contracts": [
    {
      "contractId": 24,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 80,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 13,
      "endTick": 16,
      "status": "ACTIVE"
    },
    {
      "contractId": 25,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 45,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 13,
      "endTick": 16,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9,
    10,
    13,
    18,
    21
  ],
  "cancelled": [
    4
  ]
}
[11:51:53] event: heartbeat
{}
[11:52:03] event: tick
{
  "tick": 15,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 115040,
      "balance": 109602,
      "totalRevenue": 100914,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 98478,
      "balance": 93834,
      "totalRevenue": 74510,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

### 11:52:13  PUT /stores/27/pricing

> **Why:** Last tick: Crossroads holds 118 + 80 arriving = 198, but sold only ~102 at 46. Leftovers count at 18, so maximise (p-18)*demand -> p~39.5; set 40 to clear ~150.

```bash
curl -X PUT http://localhost:8080/stores/27/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":40}'
```

Server replied **HTTP 200**:

```json

```

### 11:52:13  PUT /stores/29/pricing

> **Why:** Last tick: South Rim has 1 + 45 arriving = 46, sold 56 at 39; 41 still clears ~46.

```bash
curl -X PUT http://localhost:8080/stores/29/pricing -H "X-Api-Key: beta-key-00000000200000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":41}'
```

Server replied **HTTP 200**:

```json

```

### 11:52:33  GET /stream (SSE, up to 40s)

> **Why:** Final prices set; waiting for tick 16 / FINISHED

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: beta-key-00000000200000000000000"
```

Server pushed 5 event(s):

```text
[11:52:13] event: tick
{
  "tick": 15,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 115040,
      "balance": 109602,
      "totalRevenue": 100914,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 98478,
      "balance": 93834,
      "totalRevenue": 74510,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:52:13] event: market
{
  "stores": [
    {
      "storeId": 27,
      "storeName": "Crossroads Bazaar",
      "rating": 2.939925922949082,
      "shelfCapacity": 400,
      "usedShelfSpace": 87,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 87
        }
      ]
    },
    {
      "storeId": 29,
      "storeName": "South Rim Post",
      "rating": 2.89256932812792,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 0
        }
      ]
    }
  ]
}
[11:52:13] event: contracts
{
  "contracts": [
    {
      "contractId": 24,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 27,
      "quantityPerTick": 80,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 13,
      "endTick": 16,
      "status": "ACTIVE"
    },
    {
      "contractId": 25,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 29,
      "quantityPerTick": 45,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": 13,
      "endTick": 16,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    3,
    7,
    8,
    9,
    10,
    13,
    18,
    21
  ],
  "cancelled": [
    4
  ]
}
[11:52:23] event: heartbeat
{}
[11:52:33] event: tick
{
  "tick": 16,
  "phase": "FINISHED",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 117885,
      "balance": 117687,
      "totalRevenue": 108999,
      "classificationStatus": null,
      "dsqReason": null
    },
    {
      "teamName": "Team Alpha",
      "score": 101901,
      "balance": 100191,
      "totalRevenue": 80867,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
```

## Beta note (final, tick 16)
FINISHED: Beta 117,885 vs Alpha 101,901 (revenue 109.0k vs 80.9k). Winning moves: paying 13k for Crossroads (the only two-zone store), pricing near the profit-max 38-41, and renewing contracts one tick early so shelves never ran dry after tick 3. Lessons: losing the slow first round cost nothing; the tick-15 jump to 46 was too high and left 87 units at 18 each, so endgame price cuts should be smaller.
