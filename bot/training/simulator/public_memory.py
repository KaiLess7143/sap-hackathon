"""Short history of information available through auction SSE and public APIs.

Only the highest bid visible at each auction poll is recorded. Team balances
and revenue come from the public leaderboard; supplier use comes from the
public supplier endpoint. Contract details are intentionally absent.

`events` keeps each team's last public events as (kind, x, y):
kind 1.0 = became high bidder (x = amount / starting balance),
kind 0.5 = tick (x = balance change, y = revenue change, both / starting balance).
"""
from __future__ import annotations

from collections import deque


class PublicMemory:
    def __init__(self, team_ids: list[int], starting_balance: int,
                 supplier_count: int, window: int = 5, event_window: int = 8):
        self.bids = {team_id: [] for team_id in team_ids}
        self._seen_round_high: dict[int, tuple[int, int, int]] = {}
        self._prior_balance = {team_id: starting_balance for team_id in team_ids}
        self.balance_change = {team_id: 0 for team_id in team_ids}
        self.supplier_use = [deque(maxlen=window) for _ in range(supplier_count)]
        self.scale = max(1, starting_balance)
        self._prior_revenue = {team_id: 0 for team_id in team_ids}
        self.events = {team_id: deque(maxlen=event_window) for team_id in team_ids}

    def observe_auction_poll(self, rounds) -> None:
        for auction in rounds:
            high = auction.high_bid
            if high is None or high.team_id not in self.bids:
                continue
            marker = (high.team_id, high.amount, high.timestamp_ms)
            if self._seen_round_high.get(auction.id) != marker:
                self._seen_round_high[auction.id] = marker
                self.bids[high.team_id].append(high.amount)
                self.events[high.team_id].append((1.0, high.amount / self.scale, 0.0))

    def observe_tick(self, teams, suppliers, used_capacity) -> None:
        for team_id, team in teams.items():
            self.balance_change[team_id] = team.balance - self._prior_balance[team_id]
            self._prior_balance[team_id] = team.balance
            revenue = team.total_revenue - self._prior_revenue[team_id]
            self._prior_revenue[team_id] = team.total_revenue
            self.events[team_id].append((0.5, self.balance_change[team_id] / self.scale, revenue / self.scale))
        for index, supplier in enumerate(suppliers):
            self.supplier_use[index].append(
                used_capacity[index] / supplier.capacity_per_tick)

    def rival_features(self, teams, learner_id: int, scale: int,
                       max_rivals: int) -> list[float]:
        features = []
        for team_id in sorted(t for t in teams if t != learner_id)[:max_rivals]:
            bids = self.bids[team_id]
            team = teams[team_id]
            features += [min(len(bids), 20) / 20.0,
                         sum(bids) / len(bids) / scale if bids else 0.0,
                         max(bids) / scale if bids else 0.0,
                         team.balance / scale,
                         self.balance_change[team_id] / scale,
                         team.total_revenue / scale]
        features += [0.0] * (6 * (max_rivals - min(max_rivals, len(teams) - 1)))
        return features

    def supplier_features(self, max_suppliers: int) -> list[float]:
        values = [sum(history) / len(history) if history else 0.0
                  for history in self.supplier_use[:max_suppliers]]
        return values + [0.0] * (max_suppliers - len(values))
