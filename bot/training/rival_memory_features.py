"""The 29 inputs of the parameter MLP (openspec/changes/tune-strategy-bots, D3 and D10).

Only public data and the bot's own state. Every value is a ratio or a fraction:
no store, zone or supplier ids and no absolute map values, so one network works
on any map and lobby size.
"""
from __future__ import annotations

from statistics import mean

from .simulator.engine import PLAYING, Engine

FEATURE_COUNT = 29
AGGRESSIVE_BID = 0.15  # of the starting balance


def _clip(value: float, high: float = 1.0) -> float:
    return max(0.0, min(high, value))


def _mean(values, default: float = 0.0) -> float:
    return mean(values) if values else default


def features(engine: Engine, team_id: int, memory=None, names: dict[int, str] | None = None) -> list[float]:
    """`memory` is an interface.RivalMemory and `names` maps team id to teamName (cross-game part)."""
    team, start = engine.teams[team_id], max(1, engine.starting_balance)
    teams = len(engine.teams)
    rivals = {i: t for i, t in engine.teams.items() if i != team_id}
    owned = sorted(team.owned_stores)
    playing = engine.phase == PLAYING
    eligible = {s for z in engine.map.zones for s in z.store_ids}
    auctioned = {r.store_id for r in engine.auction_rounds.values()}

    def population(sid):
        return sum(engine.map.zones[z].population for z in engine.map.stores[sid].zone_ids)

    rounds = engine.open_rounds
    average_population = _mean([population(s) for s in eligible], 1.0) or 1.0
    high = max((r.high_bid.amount for r in rounds if r.high_bid), default=0)
    zone_mates = {s for sid in owned for z in engine.map.stores[sid].zone_ids
                  for s in engine.map.zones[z].store_ids
                  if engine.store_owner[s] not in (-1, team_id)}
    own_rating = _mean([engine.store_rating[s] for s in owned], engine.rules.initial_rating)
    cheapest = min(engine.map.suppliers, key=lambda s: (s.price_per_unit, s.id))
    free = cheapest.capacity_per_tick - engine.supplier_used_capacity[cheapest.id]
    worth = engine.net_worth(team_id)
    maxima = [max(engine.public_memory.bids.get(i, ()), default=0) / start for i in rivals]
    revenue = _mean([t.total_revenue for t in rivals.values()])

    own = [
        float(playing),
        len(eligible - auctioned) / max(1, len(eligible)),
        len(owned) / 2,
        _clip(team.balance / start, 10.0) / 10,
        _mean([float(not t.owned_stores) for t in rivals.values()]),
        _clip(sum(o == -1 for o in engine.store_owner) / teams, 2.0) / 2,
        _clip(_mean([population(r.store_id) for r in rounds]) / average_population, 3.0) / 3,
        _clip(high / start),
        _clip(max((t.balance for t in rivals.values()), default=0) / max(1, team.balance), 3.0) / 3,
        engine.tick / engine.playing_ticks,
        _clip(len(zone_mates) / 5),
        own_rating / engine.rules.max_rating,
        _mean([engine.store_stock[s] / engine.map.stores[s].shelf_capacity for s in owned]),
        _clip(free / cheapest.capacity_per_tick),
        _mean([float(engine.net_worth(i) < worth) for i in rivals]),
        _clip(teams / 24),
    ]
    in_game = [
        _mean([float(m > AGGRESSIVE_BID) for m in maxima]),
        _clip(_mean(maxima)),
        _clip(max(maxima, default=0.0)),
        _mean([float(bool(engine.public_memory.bids.get(i))) for i in rivals]),
        _mean([float(engine.store_rating[s] >= own_rating) for s in zone_mates]),
        _mean([engine.store_rating[s] / engine.rules.max_rating for s in zone_mates]),
        _clip(_mean([u for history in engine.public_memory.supplier_use for u in history])),
        _clip(revenue / max(1, team.total_revenue), 3.0) / 3,
    ]

    known = []
    if memory is not None and names:
        known = [(i, memory.stats[names[i]]) for i in rivals if names.get(i) in memory.stats]
    remembered_max = _mean([_clip(s["max_bid"] / start) for _, s in known])
    current_max = _mean([_clip(max(engine.public_memory.bids.get(i, ()), default=0) / start) for i, _ in known])
    across = [
        len(known) / max(1, len(rivals)),
        _clip(_mean([s["first_store_bid"] / max(1, s["games"]) / start for _, s in known])),
        remembered_max,
        _mean([s["qualified"] / max(1, s["games"]) for _, s in known]),
        current_max - remembered_max if known else 0.0,  # are the old statistics still true?
    ]
    result = own + in_game + across
    assert len(result) == FEATURE_COUNT, len(result)
    return result
