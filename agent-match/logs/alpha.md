
### 11:39:16  GET /teams/me

> **Why:** Identify as Team Alpha in lobby

```bash
curl -X GET http://localhost:8080/teams/me -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json
{
    "balance": 0,
    "displayName": "Team Alpha",
    "teamName": "Team Alpha"
}
```

### 11:39:16  GET /game/state

> **Why:** Study map: zones, stores, phase

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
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
            "connected": false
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

### 11:39:16  GET /suppliers

> **Why:** Study supplier prices and capacity

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:39:53  GET /stream (SSE, up to 20s)

> **Why:** Lobby: identified; reservation ~61 (3x avg 20.33), optimal price ~40 at cost 20. Waiting for auction.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 6 event(s):

```text
[11:39:22] event: tick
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
[11:39:22] event: market
{
  "stores": []
}
[11:39:22] event: contracts
{
  "contracts": []
}
[11:39:23] event: heartbeat
{}
[11:39:33] event: auction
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
[11:39:38] event: heartbeat
{}
```

### 11:39:57  POST /auction/bid

> **Why:** Round 1 North Gate Post (North, 300 shelf) open at 0. Est. profit ~10/customer/tick at price ~40; ~130-200 customers -> worth ~15-25k. Opening at 4000.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"roundId":1,"amount":4000}'
```

Server replied **HTTP 200**:

```json

```

### 11:40:08  GET /stream (SSE, up to 8s)

> **Why:** watch round 1

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:39:57] event: tick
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
[11:39:57] event: market
{
  "stores": []
}
[11:39:57] event: contracts
{
  "contracts": []
}
```

### 11:40:23  GET /stream (SSE, up to 8s)

> **Why:** watch round 1, leading at 4000

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:40:10] event: tick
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
[11:40:10] event: auction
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
[11:40:10] event: market
{
  "stores": []
}
[11:40:10] event: contracts
{
  "contracts": []
}
[11:40:11] event: auction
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
```

### 11:40:26  POST /auction/bid

> **Why:** Beta raised North Gate Post to 5000; ~10s left. Raising to 7000, still well under ~15k value estimate.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"roundId":1,"amount":7000}'
```

Server replied **HTTP 200**:

```json

```

### 11:40:38  GET /stream (SSE, up to 8s)

> **Why:** watch round 1 end

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 7 event(s):

```text
[11:40:26] event: tick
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
[11:40:26] event: market
{
  "stores": []
}
[11:40:26] event: contracts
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
[11:40:33] event: auction
{
  "roundId": 1,
  "storeName": "North Gate Post",
  "shelfCapacity": 300,
  "currentHighBid": 7000,
  "currentLeader": "Team Alpha",
  "endsAtEpochMs": 1796463633554,
  "restricted": false,
  "status": "CLOSED",
  "zoneNames": [
    "North Dunes"
  ],
  "winOutcome": "HIGH_BIDDER"
}
[11:40:33] event: auction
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
```

### 11:40:53  GET /stream (SSE, up to 8s)

> **Why:** Won North Gate Post at 7000. Watching for round 2.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:40:40] event: tick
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
[11:40:40] event: auction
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
[11:40:40] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:40:40] event: contracts
{
  "contracts": []
}
```

### 11:40:57  POST /auction/bid

> **Why:** Round 2 Crossroads Bazaar serves both zones (700 pop), 400 shelf: most valuable store. Opening at 8000.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"roundId":2,"amount":8000}'
```

Server replied **HTTP 400**:

```json
{
    "code": "BID_TOO_LOW",
    "error": "Bid must exceed current high bid of 8000"
}
```

### 11:40:57  PUT /stores/25/pricing

> **Why:** Set North Gate Post price 38 (~reservation 61 x0.62, near profit optimum vs cost ~20; slightly competitive for rating)

```bash
curl -X PUT http://localhost:8080/stores/25/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":38}'
```

Server replied **HTTP 200**:

```json

```

### 11:41:08  GET /stream (SSE, up to 8s)

> **Why:** watch round 2

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:40:57] event: tick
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
[11:40:57] event: auction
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
[11:40:57] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:40:57] event: contracts
{
  "contracts": []
}
```

### 11:41:11  POST /auction/bid

> **Why:** Beta at 8000 on Crossroads (~230 customers across both zones, ~30k profit potential). Raising to 12000.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"roundId":2,"amount":12000}'
```

Server replied **HTTP 200**:

```json

```

### 11:41:22  GET /stream (SSE, up to 8s)

> **Why:** watch round 2

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:41:11] event: tick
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
[11:41:11] event: auction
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
[11:41:11] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:41:11] event: contracts
{
  "contracts": []
}
[11:41:11] event: auction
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
```

### 11:41:34  GET /stream (SSE, up to 8s)

> **Why:** leading Crossroads at 12000, ~11s left

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:41:24] event: tick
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
[11:41:24] event: auction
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
[11:41:24] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:41:24] event: contracts
{
  "contracts": []
}
```

### 11:41:51  GET /stream (SSE, up to 8s)

> **Why:** Crossroads round ending; Beta bid 13000

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:41:36] event: tick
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
[11:41:36] event: auction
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
[11:41:36] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:41:36] event: contracts
{
  "contracts": []
}
[11:41:38] event: heartbeat
{}
```

### 11:41:54  POST /auction/bid

> **Why:** Beta won Crossroads at 13000. Round 3 South Rim Post (South, 300 shelf): diversify into South Dunes. Bidding 5000.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"roundId":3,"amount":5000}'
```

Server replied **HTTP 200**:

```json

```

### 11:42:04  GET /stream (SSE, up to 8s)

> **Why:** watch round 3

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:41:54] event: tick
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
[11:41:54] event: auction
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
[11:41:54] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:41:54] event: contracts
{
  "contracts": []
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
```

### 11:42:21  GET /stream (SSE, up to 8s)

> **Why:** leading South Rim at 5000

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:42:06] event: tick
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
[11:42:06] event: auction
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
[11:42:06] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:06] event: contracts
{
  "contracts": []
}
[11:42:08] event: heartbeat
{}
```

### 11:42:34  GET /stream (SSE, up to 8s)

> **Why:** Beta at 6000 on South Rim. Letting it go: Beta would hit 2-store cap, so I can take a remaining store for near-min bid.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:42:25] event: tick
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
[11:42:25] event: auction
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
[11:42:25] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:25] event: contracts
{
  "contracts": []
}
```

### 11:42:51  GET /stream (SSE, up to 8s)

> **Why:** waiting round 4

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:42:36] event: tick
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
[11:42:36] event: auction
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
[11:42:36] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:36] event: contracts
{
  "contracts": []
}
[11:42:38] event: heartbeat
{}
```

### 11:42:57  POST /auction/bid

> **Why:** Round 4 Southwell (South). Beta likely capped at 2 stores. Southwell gives me 200 north (shared with Crossroads) + 100 south = ~300 customers vs ~267 for Northwind, and cuts Beta's south share. Bidding 100.

```bash
curl -X POST http://localhost:8080/auction/bid -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"roundId":4,"amount":100}'
```

Server replied **HTTP 200**:

```json

```

### 11:43:08  GET /stream (SSE, up to 8s)

> **Why:** watch round 4

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:42:57] event: tick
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
[11:42:57] event: auction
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
[11:42:57] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:42:57] event: contracts
{
  "contracts": []
}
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

### 11:43:10  GET /game/state

> **Why:** Check Beta's store ownership to confirm cap

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json
{
    "phase": "AUCTION",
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
    "tick": 0,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 3.0,
            "owner": "Team Alpha",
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
            "owner": "Team Beta",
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
            "owner": "Team Beta",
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

### 11:43:23  GET /stream (SSE, up to 8s)

> **Why:** Leading Southwell at 100; Beta capped at 2 stores (Crossroads, South Rim). Waiting for close.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:43:12] event: tick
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
[11:43:12] event: auction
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
[11:43:12] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:43:12] event: contracts
{
  "contracts": []
}
```

### 11:43:34  GET /stream (SSE, up to 8s)

> **Why:** Leading Southwell at 100; Beta capped at 2 stores (Crossroads, South Rim). Waiting for close.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 4 event(s):

```text
[11:43:23] event: tick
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
[11:43:23] event: auction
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
[11:43:23] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:43:23] event: contracts
{
  "contracts": []
}
```

### 11:43:51  GET /stream (SSE, up to 8s)

> **Why:** Leading Southwell at 100; Beta capped at 2 stores (Crossroads, South Rim). Waiting for close.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:43:34] event: tick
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
[11:43:34] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 3.0,
      "shelfCapacity": 250,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:43:34] event: contracts
{
  "contracts": []
}
[11:43:38] event: heartbeat
{}
```

### 11:44:06  GET /stream (SSE, up to 8s)

> **Why:** Leading Southwell at 100; Beta capped at 2 stores (Crossroads, South Rim). Waiting for close.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:43:51] event: tick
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
[11:43:51] event: auction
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
[11:43:51] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 3.0,
      "shelfCapacity": 250,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:43:51] event: contracts
{
  "contracts": []
}
[11:43:53] event: heartbeat
{}
```

### 11:44:21  GET /stream (SSE, up to 8s)

> **Why:** Leading Southwell at 100; Beta capped at 2 stores (Crossroads, South Rim). Waiting for close.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:44:06] event: tick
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
[11:44:06] event: auction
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
[11:44:06] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 3.0,
      "shelfCapacity": 250,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:44:06] event: contracts
{
  "contracts": []
}
[11:44:08] event: heartbeat
{}
```

### 11:44:53  GET /stream (SSE, up to 15s)

> **Why:** Round 5 Northwind: I won't bid (would exceed my 2-store cap after Southwell). Waiting.

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 6 event(s):

```text
[11:44:32] event: tick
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
[11:44:32] event: auction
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
[11:44:32] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 3.0,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 3.0,
      "shelfCapacity": 250,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:44:32] event: contracts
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

### 11:44:53  GET /game/state

> **Why:** Check final ownership

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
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
    "tick": 0,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 3.0,
            "owner": "Team Alpha",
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
            "owner": "Team Beta",
            "pricing": null,
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 3.0,
            "owner": "Team Alpha",
            "pricing": [],
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 3.0,
            "owner": "Team Beta",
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

### 11:44:59  PUT /stores/28/pricing

> **Why:** Won Southwell at 100. Price 38 there too (reservation 61; effective unit cost ~25 since 4-tick contracts deliver 3x).

```bash
curl -X PUT http://localhost:8080/stores/28/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":38}'
```

Server replied **HTTP 200**:

```json

```

### 11:44:59  POST /contracts

> **Why:** Gate: ~200 north customers -> maxDemand 300, willing ~113 at 38. Contract 140/tick from Cheap Drill (18) offering 19 to win capacity priority over Beta.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":25,"quantityPerTick":140,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:44:59  POST /contracts

> **Why:** Southwell: ~100 south customers -> willing ~56 at 38. Contract 70/tick Cheap Drill @19.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":28,"quantityPerTick":70,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

## Alpha note (tick 0, post-auction)
Won North Gate Post (7000) and Southwell Market (100, after Beta hit its 2-store cap with Crossroads 13000 + South Rim 6000). Priced both at 38 vs reservation ~61. Contracted Cheap Drill @19: 140/tick to Gate, 70/tick to Southwell, 4 ticks. Plan: keep shelves stocked, undercut Beta slightly for rating.

### 11:45:03  GET /contracts

> **Why:** Verify contract status

```bash
curl -X GET http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 405**:

```json
{
    "timestamp": "2026-12-05T09:45:03.087Z",
    "status": 405,
    "error": "Method Not Allowed",
    "path": "/contracts"
}
```

### 11:45:03  GET /suppliers

> **Why:** Check supplier usage

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:45:33  GET /stream (SSE, up to 40s)

> **Why:** Tick watch: contracts queued, see activation and first sales

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 6 event(s):

```text
[11:45:05] event: tick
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
[11:45:05] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.96,
      "shelfCapacity": 300,
      "usedShelfSpace": 0,
      "inventory": []
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.96,
      "shelfCapacity": 250,
      "usedShelfSpace": 0,
      "inventory": []
    }
  ]
}
[11:45:05] event: contracts
{
  "contracts": [
    {
      "contractId": 1,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 1,
      "endTick": 4,
      "status": "ACTIVE"
    },
    {
      "contractId": 2,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 1,
      "endTick": 4,
      "status": "ACTIVE"
    }
  ]
}
[11:45:08] event: heartbeat
{}
[11:45:23] event: heartbeat
{}
[11:45:33] event: tick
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
```

### 11:45:41  POST /contracts

> **Why:** Tick 2: both shelves sold out (rev 6460 = 170 units @38), rating slipped to 2.96 from stockout. Beta has no stock yet. Adding Mid Drill (20) 100/tick @21 to Gate.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":25,"quantityPerTick":100,"offeredPrice":21,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:45:41  POST /contracts

> **Why:** Adding Mid Drill 60/tick @21 to Southwell to stop stockouts.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":28,"quantityPerTick":60,"offeredPrice":21,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:45:41  GET /game/state

> **Why:** Check Beta pricing/ratings

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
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
    "tick": 2,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 2.964,
            "owner": "Team Alpha",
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
            "rating": 2.92,
            "owner": "Team Beta",
            "pricing": null,
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.964,
            "owner": "Team Alpha",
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
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.92,
            "owner": "Team Beta",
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

### 11:46:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 3 watch: added Mid Drill supply; Beta still unpriced

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:45:44] event: tick
{
  "tick": 2,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Alpha",
      "score": 91008,
      "balance": 69960,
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
[11:45:44] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.964,
      "shelfCapacity": 300,
      "usedShelfSpace": 27,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 27
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.964,
      "shelfCapacity": 250,
      "usedShelfSpace": 13,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 13
        }
      ]
    }
  ]
}
[11:45:44] event: contracts
{
  "contracts": [
    {
      "contractId": 1,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 1,
      "endTick": 4,
      "status": "ACTIVE"
    },
    {
      "contractId": 2,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 1,
      "endTick": 4,
      "status": "ACTIVE"
    },
    {
      "contractId": 5,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 25,
      "quantityPerTick": 100,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 6,
      "status": "QUEUED"
    },
    {
      "contractId": 6,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 6,
      "status": "QUEUED"
    }
  ]
}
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

### 11:46:07  GET /game/state

> **Why:** Tick 3: sold ~171 units, small leftovers (27/13). Check Beta prices and my contract states.

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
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
            "pricing": null,
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.968,
            "owner": "Team Alpha",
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
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.88,
            "owner": "Team Beta",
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

### 11:46:07  GET /contracts/me

> **Why:** contract list

```bash
curl -X GET http://localhost:8080/contracts/me -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 405**:

```json
{
    "timestamp": "2026-12-05T09:46:07.102Z",
    "status": 405,
    "error": "Method Not Allowed",
    "path": "/contracts/me"
}
```

### 11:46:07  GET /suppliers

> **Why:** supplier usage

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:46:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 4 watch: supply now 240/130 vs demand ~113/57; expecting some shelf buildup

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:46:12] event: tick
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
[11:46:12] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.968,
      "shelfCapacity": 300,
      "usedShelfSpace": 53,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 53
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.968,
      "shelfCapacity": 250,
      "usedShelfSpace": 26,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 26
        }
      ]
    }
  ]
}
[11:46:12] event: contracts
{
  "contracts": [
    {
      "contractId": 1,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 1,
      "endTick": 4,
      "status": "ACTIVE"
    },
    {
      "contractId": 2,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": 1,
      "endTick": 4,
      "status": "ACTIVE"
    },
    {
      "contractId": 5,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 25,
      "quantityPerTick": 100,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": 3,
      "endTick": 6,
      "status": "ACTIVE"
    },
    {
      "contractId": 6,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": 3,
      "endTick": 6,
      "status": "ACTIVE"
    }
  ]
}
[11:46:23] event: heartbeat
{}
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

### 11:47:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 5 watch: demand-limited at ~172 units/tick at price 38; Mid Drill contracts should start delivering

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:46:41] event: tick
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
[11:46:41] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.9737604790419163,
      "shelfCapacity": 300,
      "usedShelfSpace": 179,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 179
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.973744600047472,
      "shelfCapacity": 250,
      "usedShelfSpace": 98,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 98
        }
      ]
    }
  ]
}
[11:46:41] event: contracts
{
  "contracts": [
    {
      "contractId": 5,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 25,
      "quantityPerTick": 100,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": 3,
      "endTick": 6,
      "status": "ACTIVE"
    },
    {
      "contractId": 6,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": 3,
      "endTick": 6,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    1,
    2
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

## Alpha note (tick 5)
Sales are demand-limited (~172 units/tick at 38), shelves now 179/98 after Mid Drill kicked in. Plan to queue next Cheap Drill batch at tick 6 so stock flows ticks 7-10 without big leftovers.

### 11:47:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 6 watch: stock ample, plan resupply contracts

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:47:08] event: tick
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
[11:47:08] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.9795115922926083,
      "shelfCapacity": 300,
      "usedShelfSpace": 165,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 165
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9789107114230076,
      "shelfCapacity": 250,
      "usedShelfSpace": 100,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 100
        }
      ]
    }
  ]
}
[11:47:08] event: contracts
{
  "contracts": [
    {
      "contractId": 5,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 25,
      "quantityPerTick": 100,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": 3,
      "endTick": 6,
      "status": "ACTIVE"
    },
    {
      "contractId": 6,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 21,
      "durationTicks": 4,
      "startTick": 3,
      "endTick": 6,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    1,
    2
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

### 11:47:43  POST /contracts

> **Why:** Tick 6: shelves 165/100, demand ~113/57 per tick, Mid contracts ending. Queue Cheap Drill @19 115/tick to Gate for next 4 ticks to match demand.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":25,"quantityPerTick":115,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:47:43  POST /contracts

> **Why:** Queue Cheap Drill @19 55/tick to Southwell matching ~57 demand.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":28,"quantityPerTick":55,"offeredPrice":19,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:48:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 7 watch: new Cheap Drill contracts queued

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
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
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.9852627055433003,
      "shelfCapacity": 300,
      "usedShelfSpace": 151,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 151
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.984076822798543,
      "shelfCapacity": 250,
      "usedShelfSpace": 102,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 102
        }
      ]
    }
  ]
}
[11:47:45] event: contracts
{
  "contracts": [
    {
      "contractId": 11,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 25,
      "quantityPerTick": 115,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 10,
      "status": "QUEUED"
    },
    {
      "contractId": 12,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 28,
      "quantityPerTick": 55,
      "offeredPrice": 19,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 10,
      "status": "QUEUED"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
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

### 11:48:05  GET /suppliers

> **Why:** My Cheap Drill contracts are QUEUED at tick 7; checking supplier capacity

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:48:13  DELETE /contracts/11

> **Why:** Cheap Drill has only 40 free (Beta holds 210); my 115/tick contract stays QUEUED while its endTick 10 runs out. Cancelling to move to Mid Drill (350 free).

```bash
curl -X DELETE http://localhost:8080/contracts/11 -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:48:13  DELETE /contracts/12

> **Why:** Same for Southwell 55/tick queued contract: cancel and move to Mid Drill.

```bash
curl -X DELETE http://localhost:8080/contracts/12 -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:48:13  POST /contracts

> **Why:** Replace: Mid Drill @20 115/tick to Gate, 4 ticks, capacity free.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":25,"quantityPerTick":115,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:48:13  POST /contracts

> **Why:** Replace: Mid Drill @20 55/tick to Southwell, 4 ticks.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":9,"storeId":28,"quantityPerTick":55,"offeredPrice":20,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:48:13  GET /teams/me

> **Why:** balance check

```bash
curl -X GET http://localhost:8080/teams/me -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json
{
    "balance": 86418,
    "displayName": "Team Alpha",
    "teamName": "Team Alpha"
}
```

### 11:48:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 8 watch: Mid Drill replacement contracts should activate

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:48:15] event: tick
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
[11:48:15] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.9910138187939923,
      "shelfCapacity": 300,
      "usedShelfSpace": 37,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 37
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9892429341740785,
      "shelfCapacity": 250,
      "usedShelfSpace": 44,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 44
        }
      ]
    }
  ]
}
[11:48:15] event: contracts
{
  "contracts": [
    {
      "contractId": 14,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 25,
      "quantityPerTick": 115,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 11,
      "status": "QUEUED"
    },
    {
      "contractId": 15,
      "supplierId": 9,
      "supplierName": "Mid Drill",
      "storeId": 28,
      "quantityPerTick": 55,
      "offeredPrice": 20,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 11,
      "status": "QUEUED"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
  ],
  "cancelled": [
    11,
    12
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

### 11:48:37  GET /game/state

> **Why:** Revenue only 3078 this tick for ~172 units; checking my prices and supplier usage

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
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
            "pricing": null,
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.9884475780832798,
            "owner": "Team Alpha",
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
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.8607719435530488,
            "owner": "Team Beta",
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

### 11:48:37  GET /suppliers

> **Why:** supplier usage

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:48:44  GET /teams/me

> **Why:** Before cancel balance

```bash
curl -X GET http://localhost:8080/teams/me -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json
{
    "balance": 89496,
    "displayName": "Team Alpha",
    "teamName": "Team Alpha"
}
```

### 11:48:44  DELETE /contracts/14

> **Why:** Mid Drill now 300/350 used by Beta; my Mid contracts QUEUED again with shelves at 37/44. Cancelling.

```bash
curl -X DELETE http://localhost:8080/contracts/14 -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:48:44  DELETE /contracts/15

> **Why:** Cancel queued Southwell Mid contract.

```bash
curl -X DELETE http://localhost:8080/contracts/15 -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:48:44  GET /teams/me

> **Why:** After cancel balance (measures queued-cancel refund)

```bash
curl -X GET http://localhost:8080/teams/me -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json
{
    "balance": 100376,
    "displayName": "Team Alpha",
    "teamName": "Team Alpha"
}
```

### 11:48:44  POST /contracts

> **Why:** Cheap Drill has 190 free now. Offer 22 (above Beta's) to get priority: 115/tick to Gate.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":25,"quantityPerTick":115,"offeredPrice":22,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:48:44  POST /contracts

> **Why:** Cheap Drill @22 55/tick to Southwell.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":8,"storeId":28,"quantityPerTick":55,"offeredPrice":22,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:48:46  GET /suppliers

> **Why:** Verify new Cheap Drill contracts took capacity

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:49:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 9 watch: Cheap Drill @22 contracts should activate (priority over lower offers)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:48:49] event: tick
{
  "tick": 8,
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
      "score": 91357,
      "balance": 77799,
      "totalRevenue": 44791,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:48:49] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.969944842712697,
      "shelfCapacity": 300,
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
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9884475780832798,
      "shelfCapacity": 250,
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
[11:48:49] event: contracts
{
  "contracts": [
    {
      "contractId": 16,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 25,
      "quantityPerTick": 115,
      "offeredPrice": 22,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 12,
      "status": "QUEUED"
    },
    {
      "contractId": 17,
      "supplierId": 8,
      "supplierName": "Cheap Drill",
      "storeId": 28,
      "quantityPerTick": 55,
      "offeredPrice": 22,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 12,
      "status": "QUEUED"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
  ],
  "cancelled": [
    11,
    12,
    14,
    15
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

### 11:49:06  GET /suppliers

> **Why:** Contracts still QUEUED with apparent free capacity; inspecting suppliers

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:49:17  DELETE /contracts/16

> **Why:** Tick 9: shelves EMPTY, Beta filled Cheap Drill to 230/250 so my @22 contracts stay QUEUED. Cancelling and moving to Deep Drill (600 cap, 0 used) to stop stockouts.

```bash
curl -X DELETE http://localhost:8080/contracts/16 -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:49:17  DELETE /contracts/17

> **Why:** Cancel queued Southwell Cheap contract.

```bash
curl -X DELETE http://localhost:8080/contracts/17 -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server replied **HTTP 200**:

```json

```

### 11:49:17  POST /contracts

> **Why:** Deep Drill @23 120/tick to Gate (demand ~113), 4 ticks; capacity guaranteed.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":10,"storeId":25,"quantityPerTick":120,"offeredPrice":23,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:49:17  POST /contracts

> **Why:** Deep Drill @23 60/tick to Southwell (demand ~57), 4 ticks.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":10,"storeId":28,"quantityPerTick":60,"offeredPrice":23,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:49:17  PUT /stores/25/pricing

> **Why:** Cost now ~23 so raise price 38->40 (optimum ~(61+23)/2=42; keep slight discount for rating)

```bash
curl -X PUT http://localhost:8080/stores/25/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":40}'
```

Server replied **HTTP 200**:

```json

```

### 11:49:17  PUT /stores/28/pricing

> **Why:** Southwell price 38->40 same reasoning

```bash
curl -X PUT http://localhost:8080/stores/28/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":40}'
```

Server replied **HTTP 200**:

```json

```

## Alpha note (tick 9)
Lost two capacity races: Beta filled Cheap then Mid Drill right after I queued, leaving my contracts QUEUED and shelves empty by tick 9 (cancel costs 20%). Switched to Deep Drill (600 cap, uncontested) at 23 and raised price to 40 to match the higher cost.

### 11:49:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 10 watch: Deep Drill contracts should activate

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:49:20] event: tick
{
  "tick": 9,
  "phase": "PLAYING",
  "leaderboard": [
    {
      "teamName": "Team Beta",
      "score": 95466,
      "balance": 81916,
      "totalRevenue": 52908,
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
[11:49:20] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.929944842712697,
      "shelfCapacity": 300,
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
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9484475780832797,
      "shelfCapacity": 250,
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
[11:49:20] event: contracts
{
  "contracts": [
    {
      "contractId": 19,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 120,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 13,
      "status": "QUEUED"
    },
    {
      "contractId": 20,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 13,
      "status": "QUEUED"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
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

### 11:49:39  GET /suppliers

> **Why:** Deep Drill contracts show QUEUED in tick-10 snapshot; checking supplier usage to see if they activated

```bash
curl -X GET http://localhost:8080/suppliers -H "X-Api-Key: alpha-key-0000000100000000000000"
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

### 11:49:39  GET /game/state

> **Why:** check leaderboard names

```bash
curl -X GET http://localhost:8080/game/state -H "X-Api-Key: alpha-key-0000000100000000000000"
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
    "tick": 10,
    "storeRevenueVisible": false,
    "storeRevenueSummaryVisible": false,
    "supplierAssociationsVisible": false,
    "stores": [
        {
            "id": 25,
            "name": "North Gate Post",
            "rating": 2.889944842712697,
            "owner": "Team Alpha",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 40
                }
            ],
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
            "rating": 2.9402441174388216,
            "owner": "Team Beta",
            "pricing": null,
            "financials": null
        },
        {
            "id": 28,
            "name": "Southwell Market",
            "rating": 2.9084475780832797,
            "owner": "Team Alpha",
            "pricing": [
                {
                    "productCategory": "PRODUCE",
                    "qualityTier": "STANDARD",
                    "price": 40
                }
            ],
            "financials": null
        },
        {
            "id": 29,
            "name": "South Rim Post",
            "rating": 2.8723766580291845,
            "owner": "Team Beta",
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

### 11:50:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 11 watch: Deep Drill 120/60 now active (Deep usedCapacity 180)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:49:42] event: tick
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
[11:49:42] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.889944842712697,
      "shelfCapacity": 300,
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
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9084475780832797,
      "shelfCapacity": 250,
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
[11:49:42] event: contracts
{
  "contracts": [
    {
      "contractId": 19,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 120,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 20,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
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

### 11:50:14  POST /contracts

> **Why:** Tick 11: Deep delivered 180, sold out again (stockout hurts rating 2.89/2.91). Beta leads 100185 vs 97388. Queue Deep @23 140/tick to Gate covering ticks 13-15, with overlap at 13 building a buffer (shelf 300).

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":10,"storeId":25,"quantityPerTick":140,"offeredPrice":23,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:50:14  POST /contracts

> **Why:** Deep @23 70/tick to Southwell covering ticks 13-15.

```bash
curl -X POST http://localhost:8080/contracts -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"supplierId":10,"storeId":28,"quantityPerTick":70,"offeredPrice":23,"durationTicks":4}'
```

Server replied **HTTP 200**:

```json

```

### 11:50:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 12 watch

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:50:16] event: tick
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
      "score": 93524,
      "balance": 67664,
      "totalRevenue": 48340,
      "classificationStatus": null,
      "dsqReason": null
    }
  ]
}
[11:50:16] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.8945530255361396,
      "shelfCapacity": 300,
      "usedShelfSpace": 18,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 18
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.911952212151672,
      "shelfCapacity": 250,
      "usedShelfSpace": 8,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 8
        }
      ]
    }
  ]
}
[11:50:16] event: contracts
{
  "contracts": [
    {
      "contractId": 19,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 120,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 20,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 22,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 15,
      "status": "QUEUED"
    },
    {
      "contractId": 23,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": null,
      "endTick": 15,
      "status": "QUEUED"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
  ]
}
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

### 11:50:41  PUT /stores/25/pricing

> **Why:** Tick 12: demand ~154/tick at 40, but ~836 units arrive ticks 13-15 vs ~616 demand. Stock is sunk cost (end value only 18), so cut price to 36 to sell ~19% more and gain rating vs Beta.

```bash
curl -X PUT http://localhost:8080/stores/25/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":36}'
```

Server replied **HTTP 200**:

```json

```

### 11:50:41  PUT /stores/28/pricing

> **Why:** Southwell to 36, same reasoning.

```bash
curl -X PUT http://localhost:8080/stores/28/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":36}'
```

Server replied **HTTP 200**:

```json

```

## Alpha note (tick 12)
Lesson: contracts show QUEUED in the tick snapshot but activate moments later; my earlier cancels were likely premature and cost 20% each. Deep Drill supply now covers to tick 15 with a buffer; cut price to 36 to clear stock before the end. Beta leads ~105k vs 97k.

### 11:51:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 13 watch

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:50:43] event: tick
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
[11:50:43] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.8991612083595824,
      "shelfCapacity": 300,
      "usedShelfSpace": 36,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 36
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9154568462200645,
      "shelfCapacity": 250,
      "usedShelfSpace": 16,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 16
        }
      ]
    }
  ]
}
[11:50:43] event: contracts
{
  "contracts": [
    {
      "contractId": 19,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 120,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 20,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 60,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 10,
      "endTick": 13,
      "status": "ACTIVE"
    },
    {
      "contractId": 22,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 12,
      "endTick": 15,
      "status": "ACTIVE"
    },
    {
      "contractId": 23,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 12,
      "endTick": 15,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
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

> **Why:** Tick 14 watch: sold 183 at 36; no new contracts (3-delivery effective cost ~34.5 ≈ price, not worth it)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:51:09] event: tick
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
[11:51:09] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.90608985585692,
      "shelfCapacity": 300,
      "usedShelfSpace": 174,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 174
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9222965073433778,
      "shelfCapacity": 250,
      "usedShelfSpace": 85,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 85
        }
      ]
    }
  ]
}
[11:51:09] event: contracts
{
  "contracts": [
    {
      "contractId": 22,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 12,
      "endTick": 15,
      "status": "ACTIVE"
    },
    {
      "contractId": 23,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 12,
      "endTick": 15,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6,
    19,
    20
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
  ]
}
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

### 11:51:38  PUT /stores/25/pricing

> **Why:** Tick 14: shelves 174/85 with 210 more arriving; projected ~100+ leftover worth only 18 each. Cut to 33: ~206 units/tick vs 184, more revenue (6800 vs 6590) and less dead stock.

```bash
curl -X PUT http://localhost:8080/stores/25/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":33}'
```

Server replied **HTTP 200**:

```json

```

### 11:51:39  PUT /stores/28/pricing

> **Why:** Southwell to 33, same reasoning.

```bash
curl -X PUT http://localhost:8080/stores/28/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":33}'
```

Server replied **HTTP 200**:

```json

```

### 11:52:03  GET /stream (SSE, up to 40s)

> **Why:** Tick 15 watch

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:51:39] event: tick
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
[11:51:39] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.9130060806713423,
      "shelfCapacity": 300,
      "usedShelfSpace": 177,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 177
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.929136168466691,
      "shelfCapacity": 250,
      "usedShelfSpace": 94,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 94
        }
      ]
    }
  ]
}
[11:51:39] event: contracts
{
  "contracts": [
    {
      "contractId": 22,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 25,
      "quantityPerTick": 140,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 12,
      "endTick": 15,
      "status": "ACTIVE"
    },
    {
      "contractId": 23,
      "supplierId": 10,
      "supplierName": "Deep Drill",
      "storeId": 28,
      "quantityPerTick": 70,
      "offeredPrice": 23,
      "durationTicks": 4,
      "startTick": 12,
      "endTick": 15,
      "status": "ACTIVE"
    }
  ],
  "expired": [
    1,
    2,
    5,
    6,
    19,
    20
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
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

### 11:52:12  PUT /stores/25/pricing

> **Why:** Final tick: leftover stock still counts at 18/unit, so optimum is max (p-18)*demand(p) -> p~(61+18)/2=39.5. Raising to 39 (sell ~158 at 21 margin) beats dumping at 33 (206 at 15 margin).

```bash
curl -X PUT http://localhost:8080/stores/25/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":39}'
```

Server replied **HTTP 200**:

```json

```

### 11:52:12  PUT /stores/28/pricing

> **Why:** Southwell to 39, same end-game reasoning.

```bash
curl -X PUT http://localhost:8080/stores/28/pricing -H "X-Api-Key: alpha-key-0000000100000000000000" -H 'Content-Type: application/json' -d '{"productCategory":"PRODUCE","qualityTier":"STANDARD","price":39}'
```

Server replied **HTTP 200**:

```json

```

### 11:52:33  GET /stream (SSE, up to 40s)

> **Why:** Tick 16 watch (final)

```bash
curl -N http://localhost:8080/stream -H "X-Api-Key: alpha-key-0000000100000000000000"
```

Server pushed 5 event(s):

```text
[11:52:12] event: tick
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
[11:52:12] event: market
{
  "stores": [
    {
      "storeId": 25,
      "storeName": "North Gate Post",
      "rating": 2.923075481302257,
      "shelfCapacity": 300,
      "usedShelfSpace": 163,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 163
        }
      ]
    },
    {
      "storeId": 28,
      "storeName": "Southwell Market",
      "rating": 2.9396925516296912,
      "shelfCapacity": 250,
      "usedShelfSpace": 95,
      "inventory": [
        {
          "productCategory": "PRODUCE",
          "qualityTier": "STANDARD",
          "quantity": 95
        }
      ]
    }
  ]
}
[11:52:12] event: contracts
{
  "contracts": [],
  "expired": [
    1,
    2,
    5,
    6,
    19,
    20,
    22,
    23
  ],
  "cancelled": [
    11,
    12,
    14,
    15,
    16,
    17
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

## Alpha note (tick 16, FINISHED)
Final: Alpha 101,901 vs Beta 117,885 (lost by ~16k). Beta's Crossroads (both zones) out-earned my two stores; my revenue 80.9k vs 109k. Lessons: bid harder for Crossroads, never cancel a QUEUED contract right after a tick snapshot (they activate moments later; each cancel cost 20%), lock supply with 4-tick contracts early and at a premium, and avoid stockouts that dragged ratings to ~2.9.
