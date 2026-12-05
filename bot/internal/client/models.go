package client

// TeamInfo is the response of GET /teams/me.
type TeamInfo struct {
	ID      int64   `json:"id"`
	Name    string  `json:"name"`
	Cash    float64 `json:"cash"`
	Active  bool    `json:"active"`
	StoreIDs []int64 `json:"storeIds,omitempty"`
}

// GameState is the response of GET /game/state.
type GameState struct {
	Phase          string         `json:"phase"`
	Tick           int            `json:"tick"`
	AuctionSettings map[string]any `json:"auctionSettings,omitempty"`
}

// Supplier is one entry of GET /suppliers.
type Supplier struct {
	ID              int64   `json:"id"`
	ProductCategory string  `json:"productCategory"`
	QualityTier     string  `json:"qualityTier"`
	CostPerUnit     float64 `json:"costPerUnit"`
	Capacity        int     `json:"capacity"`
}

// Store is the response of GET /stores/{id}.
type Store struct {
	ID       int64   `json:"id"`
	Name     string  `json:"name"`
	ZoneID   int64   `json:"zoneId"`
	OwnerID  int64   `json:"ownerId,omitempty"`
	Rating   float64 `json:"rating"`
	Capacity int     `json:"shelfCapacity"`
}

// BidRequest is the body of POST /auction/bid.
type BidRequest struct {
	RoundID int64   `json:"roundId"`
	Amount  float64 `json:"amount"`
}

// ContractRequest is the body of POST /contracts.
type ContractRequest struct {
	SupplierID      int64   `json:"supplierId"`
	StoreID         int64   `json:"storeId"`
	QuantityPerTick int     `json:"quantityPerTick"`
	OfferedPrice    float64 `json:"offeredPrice"`
	DurationTicks   int     `json:"durationTicks"`
}

// PricingRequest is the body of PUT /stores/{id}/pricing.
type PricingRequest struct {
	ProductCategory string  `json:"productCategory"`
	QualityTier     string  `json:"qualityTier"`
	Price           float64 `json:"price"`
}

// LeaderboardEntry is one row of GET /leaderboard.
type LeaderboardEntry struct {
	TeamID   int64   `json:"teamId"`
	TeamName string  `json:"teamName"`
	NetWorth float64 `json:"netWorth"`
	Rank     int     `json:"rank"`
}

// Event is one message from the SSE /stream endpoint. Raw holds the
// undecoded JSON payload so callers can decode into the shape they need
// once they know Type.
type Event struct {
	Type string
	Raw  []byte
}
