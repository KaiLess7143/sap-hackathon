"""Discrete two-store expert used to initialize the RL policy."""
from __future__ import annotations

from .env import BID_BUCKETS, PRICE_BUCKETS, QTY_BUCKETS, CONTRACT_SIGN, CONTRACT_NONE
from .simulator.engine import AUCTION, Engine


def expert_action(engine: Engine, team_id: int = 0) -> dict:
    team = engine.teams[team_id]
    if engine.phase == AUCTION:
        candidates = sorted(engine.open_rounds, key=lambda a: (
            sum(engine.map.zones[z].population for z in engine.map.stores[a.store_id].zone_ids),
            len(engine.map.stores[a.store_id].zone_ids)), reverse=True)
        sid = candidates[0].store_id
        for auction in candidates:
            store = engine.map.stores[auction.store_id]
            if len(store.zone_ids) < 2 or len(team.owned_stores) >= engine.max_stores_per_team:
                continue
            if auction.high_bid and auction.high_bid.team_id == team_id:
                continue
            minimum = auction.high_bid.amount + 1 if auction.high_bid else 1
            if minimum > min(team.balance - int(engine.starting_balance * .20),
                             engine.rules.auction_max_bid, 30_000):
                continue
            # The legal minimum is applied by bid_from_auction_action. Aim for
            # a cheap first bid; increase automatically if a rival leads.
            bucket = min(range(len(BID_BUCKETS)), key=lambda i:
                         abs(BID_BUCKETS[i] * team.balance - max(1_000, minimum)))
            return {"auction_store": auction.store_id, "participate": 1,
                    "bid_bucket": bucket}
        return {"auction_store": sid, "participate": 0, "bid_bucket": 0}

    price_index = min(range(len(PRICE_BUCKETS)), key=lambda i:
                      abs(PRICE_BUCKETS[i] * engine._reservation_price - 45))
    suppliers = sorted(engine.map.suppliers, key=lambda s: (s.price_per_unit, s.id))
    playing = []
    for slot in range(2):
        owned = sorted(team.owned_stores)
        if slot >= len(owned):
            playing.append({"price_bucket": price_index, "contract_action": CONTRACT_NONE,
                            "supplier": 0, "qty_bucket": 0, "markup_bucket": 0,
                            "duration_bucket": 2})
            continue
        sid = owned[slot]
        supplier = suppliers[slot % len(suppliers)]
        live = [c for c in team.contracts.values()
                if c.store_id == sid and c.status in ("QUEUED", "ACTIVE")]
        ready = not any(c.status == "QUEUED" or c.end_tick > engine.tick + 1 for c in live)
        ready &= engine.tick < engine.playing_ticks - 2
        max_qty = min(engine.map.stores[sid].shelf_capacity, supplier.capacity_per_tick)
        qty_index = min(range(len(QTY_BUCKETS)), key=lambda i:
                        abs(QTY_BUCKETS[i] * max_qty - 225))
        playing.append({"price_bucket": price_index,
                        "contract_action": CONTRACT_SIGN if ready else CONTRACT_NONE,
                        "supplier": supplier.id, "qty_bucket": qty_index,
                        "markup_bucket": 0, "duration_bucket": 2})
    return {"playing": playing}
