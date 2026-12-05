"""Virtual-clock port of AuctionService, AuctionBidLimiter and calculateBatches.

The caller controls request arrival order. Advancing time polls at the server's
configured interval; no real sleeping is necessary. A bid at the deadline fails
even if the next auction poll has not yet closed the round.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Bid:
    team_id: int
    amount: int
    timestamp_ms: int


@dataclass
class AuctionRound:
    id: int
    store_id: int
    ends_at_ms: int
    bids: list[Bid] = field(default_factory=list)
    status: str = "OPEN"
    winner: tuple[int, int] | None = None
    win_outcome: str | None = None

    @property
    def high_bid(self):
        return self.bids[-1] if self.bids else None


def zone_batches(game_map):
    # Upstream comment says smallest neighbour, but the code always prefers next.
    assigned, batches = set(), []
    for zone in sorted(game_map.zones, key=lambda z: z.id):
        batch = []
        for sid in zone.store_ids:
            if sid not in assigned:
                batch.append(sid)
                assigned.add(sid)
        if batch:
            batches.append(batch)
    while len(batches) > 1:
        singleton = next((i for i, batch in enumerate(batches) if len(batch) == 1), None)
        if singleton is None:
            break
        neighbour = singleton + 1 if singleton + 1 < len(batches) else singleton - 1
        batches[neighbour].extend(batches.pop(singleton))
    return batches


class AuctionMixin:
    def _init_auction(self, auction_order=None):
        eligible = {sid for zone in self.map.zones for sid in zone.store_ids}
        if self.rules.auction_strategy == "ZONE_PARALLEL":
            if auction_order is not None:
                raise ValueError("auction_order applies only to sequential auctions")
            self._auction_batches = zone_batches(self.map)
        else:
            order = sorted(eligible) if auction_order is None else list(auction_order)
            if set(order) != eligible or len(order) != len(eligible):
                raise ValueError("auction_order must contain each eligible store exactly once")
            if auction_order is None:
                self.rng.shuffle(order)  # upstream set order is unspecified; injectable for replay
            self._auction_batches = [[sid] for sid in order]
        self._auction_order = [sid for batch in self._auction_batches for sid in batch]
        self._auction_index = 0
        self._auction_batch = 0
        self.auction_rounds = {}
        self.now_ms = 0
        self._next_poll_ms = self.rules.auction_poll_interval_ms
        self._last_bid_attempt = {}
        self.last_bid_error = None
        self.last_auction_result = None
        self.phase = "AUCTION"
        self._open_batch()

    @property
    def open_rounds(self):
        return [r for r in self.auction_rounds.values() if r.status == "OPEN"]

    @property
    def current_auction_store(self):
        return self.open_rounds[0].store_id if self.open_rounds else None

    def round_for_store(self, store_id):
        return next((r for r in self.open_rounds if r.store_id == store_id), None)

    def _open_batch(self):
        if self._auction_batch >= len(self._auction_batches):
            self.phase = "PLAYING"
            return
        for sid in self._auction_batches[self._auction_batch]:
            rid = len(self.auction_rounds) + 1
            self.auction_rounds[rid] = AuctionRound(rid, sid, self.now_ms + self.rules.auction_round_duration_ms)
        self._auction_batch += 1

    def submit_bid(self, team_id, round_id, amount):
        """Return acceptance, with the server error code in last_bid_error.

        Models authenticated, well-formed requests. Even a rejected admitted
        attempt consumes the team-wide cooldown; throttled attempts do not.
        """
        self.last_bid_error = None
        def reject(code):
            self.last_bid_error = code
            return False
        if team_id not in self.teams:
            return reject("NOT_PARTICIPANT")
        last = self._last_bid_attempt.get(team_id)
        if last is not None and self.now_ms - last < self.rules.auction_bid_cooldown_ms:
            return reject("BID_RATE_LIMITED")
        self._last_bid_attempt[team_id] = self.now_ms
        if self.phase != "AUCTION":
            return reject("WRONG_PHASE")
        if type(amount) is not int or not self.rules.auction_min_bid <= amount <= self.rules.auction_max_bid:
            return reject("BID_OUT_OF_RANGE")
        r = self.auction_rounds.get(round_id)
        if r is None or r.status != "OPEN":
            return reject("NO_OPEN_ROUND")
        if self.now_ms >= r.ends_at_ms:
            return reject("ROUND_EXPIRED")
        team = self.teams[team_id]
        if team.disqualified:
            return reject("CLASSIFIED_TEAM")
        if len(team.owned_stores) >= self.max_stores_per_team:
            return reject("STORE_LIMIT_REACHED")
        if r.high_bid:
            if amount <= r.high_bid.amount:
                return reject("BID_TOO_LOW")
            if team_id == r.high_bid.team_id:
                return reject("ALREADY_LEADING")
        if amount > team.balance:
            return reject("INSUFFICIENT_FUNDS")
        r.bids.append(Bid(team_id, amount, self.now_ms))
        team.identified = True
        return True

    def advance_auction(self, elapsed_ms):
        if type(elapsed_ms) is not int or elapsed_ms < 0:
            raise ValueError("elapsed_ms must be a nonnegative integer")
        target = self.now_ms + elapsed_ms
        while self.phase == "AUCTION" and self._next_poll_ms <= target:
            self.now_ms = self._next_poll_ms
            self._next_poll_ms += self.rules.auction_poll_interval_ms
            rounds = self.open_rounds
            self.public_memory.observe_auction_poll(rounds)
            if rounds and all(self.now_ms >= r.ends_at_ms for r in rounds):
                rounds.sort(key=lambda r: (-r.high_bid.amount, r.high_bid.timestamp_ms)
                            if r.high_bid else (0, float("inf")))
                for r in rounds:
                    self._close_round(r)
                self._open_batch()
        self.now_ms = target

    def _close_round(self, r):
        for index, bid in enumerate(reversed(r.bids)):
            team = self.teams[bid.team_id]
            # Upstream closeRound checks participation, store cap and funds.
            if len(team.owned_stores) >= self.max_stores_per_team or team.balance < bid.amount:
                continue
            team.balance -= bid.amount
            team.owned_stores.add(r.store_id)
            self.store_owner[r.store_id] = bid.team_id
            r.winner = (bid.team_id, bid.amount)
            r.win_outcome = "FALLBACK" if index else "HIGH_BIDDER"
            break
        if r.winner is None:
            r.win_outcome = "NO_WINNER" if r.bids else "NO_BIDS"
        r.status = "CLOSED"
        self._auction_index += 1
        self.last_auction_result = {"store_id": r.store_id, "winner": r.winner, "win_outcome": r.win_outcome}

    def step_auction_round(self, bids):
        """Scripted-test convenience: submit ordered requests, then close batch.

        This is NOT a sealed auction: equal/lower offers and cooldown violations
        are rejected in insertion order. Training uses submit_bid directly.
        """
        if self.phase != "AUCTION":
            raise RuntimeError("auction has finished")
        r = self.open_rounds[0]
        for team_id, amount in bids.items():
            if amount is not None:
                self.submit_bid(team_id, r.id, amount)
        deadline = max(x.ends_at_ms for x in self.open_rounds)
        poll = self.rules.auction_poll_interval_ms
        close_at = ((deadline + poll - 1) // poll) * poll
        self.advance_auction(close_at - self.now_ms)
        return {"store_id": r.store_id, "winner": r.winner, "win_outcome": r.win_outcome}
