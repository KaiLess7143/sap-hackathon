"""Shared v6 observation and v1 action space (openspec/changes/define-agent-interface).

One encoder for the simulator and the live adapter (LiveEngine is an Engine).
Two views of one observation: a fixed-size flat vector for expert MLPs and
entity tokens with a padding mask for the MoE router. Only public data and the
team's own state enter it. Action mapping enforces server rules only; budget
choices belong to strategies.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .simulator.engine import AUCTION, FINISHED, LOBBY, PLAYING, Engine
from .simulator.rules import java_round

OBSERVATION_VERSION = 7
ACTION_VERSION = 2  # 2: bid grid changed (same size)
MAX_STORES, MAX_ZONES, MAX_SUPPLIERS, MAX_RIVALS = 32, 12, 10, 31
MAX_SLOTS = 2  # owned-store slots decided per tick; the server cap is 2
RIVAL_EVENTS = 8

# Auction bid head: 0 pass, 1 minimum raise, 2-5 visible high bid x factor, 6-11 cash x fraction.
# Rule bots bid once, near the end of a round (snipe), often a jump to a cash-sized cap: a bid below
# the bot's own amount loses the store. The grid therefore reaches 95% of cash, and a rule bot's amount is
# mapped to the smallest grid point >= it (auction_action_from_bid), never to a lower one.
BID_RAISES = (1.10, 1.25, 1.50, 2.00)
BID_REF_FLOOR = 50  # reference for the raise factors when nobody has bid yet (rule bots open at ~50)
BID_CASH = (0.05, 0.10, 0.20, 0.35, 0.60, 0.95)
BID_PASS, BID_MIN = 0, 1
N_BID = 2 + len(BID_RAISES) + len(BID_CASH)
# Playing heads.
SHIELD = 32  # price choice 32 = ceil(reservation): zero demand while the shelf is empty
N_PRICE = 33  # 0-31: reservation - 1 - 2k, then the shield
N_MARKUP = 6  # +0..+5 money units over list price
QTY_FRACTIONS = tuple((i + 1) / 16 for i in range(16))
DURATION_FRACTIONS = (0.2, 0.4, 0.6, 0.8, 1.0)
CONTRACT_NONE, CONTRACT_SIGN, CONTRACT_CANCEL = 0, 1, 2
HEADS = {"store": MAX_STORES, "bid": N_BID, "price": N_PRICE, "contract": 3, "supplier": MAX_SUPPLIERS,
         "markup": N_MARKUP, "quantity": len(QTY_FRACTIONS), "duration": len(DURATION_FRACTIONS)}

TOKEN_TYPES = ("global", "self", "store", "supplier", "zone", "rival")
RIVAL_STAT_FIELDS = ("games", "first_store_bid", "max_bid", "stores_won", "final_score", "qualified")


class InterfaceCapacityError(ValueError):
    """The map or roster exceeds the encoder caps; live play must fall back to a rule bot."""


def check_caps(engine: Engine) -> None:
    m = engine.map
    for name, have, cap in (("stores", len(m.stores), MAX_STORES), ("zones", len(m.zones), MAX_ZONES),
                            ("suppliers", len(m.suppliers), MAX_SUPPLIERS), ("rivals", len(engine.teams) - 1, MAX_RIVALS)):
        if have > cap:
            raise InterfaceCapacityError(f"{name}: {have} exceeds cap {cap}")
    if engine.max_stores_per_team > MAX_SLOTS:
        raise InterfaceCapacityError(f"stores per team: {engine.max_stores_per_team} exceeds cap {MAX_SLOTS}")


# ----------------------------------------------------------------- rival memory

@dataclass
class RivalMemory:
    """Public per-teamName statistics carried across games (design D8)."""
    stats: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, path) -> "RivalMemory":
        p = Path(path)
        return cls(json.loads(p.read_text())) if p.exists() else cls()

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(self.stats, indent=1, sort_keys=True))

    def features(self, name: Optional[str], scale: float) -> list[float]:
        s = self.stats.get(name) if name else None
        if not s:
            return [0.0] * len(RIVAL_STAT_FIELDS) + [1.0]
        g = max(1, s["games"])
        return [min(s["games"], 10) / 10.0, s["first_store_bid"] / g / scale, s["max_bid"] / scale,
                s["stores_won"] / g / MAX_SLOTS, s["final_score"] / g / scale, s["qualified"] / g, 0.0]

    def record_game(self, engine: Engine, names: dict[int, str], scores: Optional[dict[int, float]] = None) -> None:
        """Adds one finished game. `scores` are public leaderboard scores; defaults to net worth (simulator)."""
        first_bid: dict[int, int] = {}
        for r in sorted(engine.auction_rounds.values(), key=lambda r: r.id):
            if r.winner and r.winner[0] not in first_bid:
                first_bid[r.winner[0]] = r.winner[1]
        for team_id, name in names.items():
            s = self.stats.setdefault(name, {k: 0 for k in RIVAL_STAT_FIELDS})
            bids = engine.public_memory.bids.get(team_id, [])
            s["games"] += 1
            s["first_store_bid"] += first_bid.get(team_id, 0)
            s["max_bid"] = max(s["max_bid"], max(bids, default=0))
            s["stores_won"] += len(engine.teams[team_id].owned_stores)
            s["final_score"] += scores[team_id] if scores else engine.net_worth(team_id)
            s["qualified"] += int(bool(engine.teams[team_id].owned_stores))


# ------------------------------------------------------------------ observation

@dataclass
class Observation:
    flat: list[float]
    tokens: list[list[float]]  # TOKEN_COUNT x TOKEN_DIM
    token_mask: list[bool]     # True = real entity, False = padding


def _rivals(engine: Engine, team_id: int) -> list[int]:
    return sorted(t for t in engine.teams if t != team_id)


def _own_slots(engine: Engine, team_id: int) -> list[Optional[int]]:
    owned = sorted(engine.teams[team_id].owned_stores)
    return (owned + [None] * MAX_SLOTS)[:MAX_SLOTS]


def reservation_price(engine: Engine) -> float:
    return engine._reservation_price  # noqa: SLF001 - simulator-internal but public by rule


def _live(team):
    return [c for c in team.contracts.values() if c.status in ("ACTIVE", "QUEUED")]


def _global(engine: Engine) -> list[float]:
    open_rounds = engine.open_rounds if engine.phase == AUCTION else []
    without_store = sum(not t.owned_stores for t in engine.teams.values())
    unsold = sum(o == -1 for o in engine.store_owner)
    time_left = max((max(0, r.ends_at_ms - engine.now_ms) for r in open_rounds), default=0)
    return [float(engine.phase == p) for p in (LOBBY, AUCTION, PLAYING, FINISHED)] + [
        engine.tick / engine.playing_ticks,
        1.0 - engine.tick / engine.playing_ticks,  # remaining / T
        math.log(engine.playing_ticks) / math.log(1000),  # horizon T, log-normalised (official length unknown)
        engine._auction_index / max(1, len(engine._auction_order)),  # noqa: SLF001
        unsold / max(1, without_store),
        without_store / len(engine.teams),
        reservation_price(engine) / 100.0,
        time_left / engine.rules.auction_round_duration_ms,
        len(engine.teams) / (MAX_RIVALS + 1)]


def _self(engine: Engine, team_id: int) -> list[float]:
    team, scale = engine.teams[team_id], engine.starting_balance
    last = engine._last_bid_attempt.get(team_id, -engine.rules.auction_bid_cooldown_ms)  # noqa: SLF001
    cooldown = max(0, engine.rules.auction_bid_cooldown_ms - (engine.now_ms - last))
    out = [team.balance / scale, len(team.owned_stores) / MAX_SLOTS,
           len(_live(team)) / engine.rules.max_live_contracts_per_team,
           len(team.contracts) / engine.rules.max_contracts_per_team,
           cooldown / engine.rules.auction_bid_cooldown_ms]
    for sid in _own_slots(engine, team_id):
        if sid is None:
            out += [0.0, 0.0, 0.0]
        else:
            out += [engine.store_stock[sid] / engine.map.stores[sid].shelf_capacity,
                    engine.store_price[sid] / reservation_price(engine),
                    engine.store_rating[sid] / engine.rules.max_rating]
    return out


def _store(engine: Engine, team_id: int, sid: int) -> list[float]:
    store, scale = engine.map.stores[sid], engine.starting_balance
    owner = engine.store_owner[sid]
    mine = owner == team_id
    visible = mine or engine.rules.public_store_visibility
    auction = engine.round_for_store(sid) if engine.phase == AUCTION else None
    high = auction.high_bid if auction else None
    population = sum(engine.map.zones[z].population for z in store.zone_ids)
    return [float(z in store.zone_ids) for z in range(MAX_ZONES)] + [
        population / 1000.0, store.shelf_capacity / 500.0, engine.store_rating[sid] / engine.rules.max_rating,
        float(mine), float(owner not in (-1, team_id)), float(owner == -1), float(auction is not None),
        high.amount / scale if high else 0.0, float(high is not None and high.team_id == team_id),
        max(0, auction.ends_at_ms - engine.now_ms) / engine.rules.auction_round_duration_ms if auction else 0.0,
        engine.store_stock[sid] / store.shelf_capacity if visible else 0.0,
        engine.store_price[sid] / reservation_price(engine) if visible else 0.0]


def _supplier(engine: Engine, team_id: int, k: int) -> list[float]:
    s = engine.map.suppliers[k]
    history = engine.public_memory.supplier_use[k]
    queued = (sum(c.quantity_per_tick for t in engine.teams.values() for c in t.contracts.values()
                  if c.supplier_id == k and c.status == "QUEUED") if engine.rules.expose_queued_demand else 0)
    mine = sum(c.quantity_per_tick for c in _live(engine.teams[team_id]) if c.supplier_id == k)
    return [s.price_per_unit / 30.0, s.capacity_per_tick / 1000.0,
            engine.supplier_used_capacity[k] / s.capacity_per_tick,
            sum(history) / len(history) if history else 0.0,
            queued / s.capacity_per_tick, mine / s.capacity_per_tick]


def _zone(engine: Engine, team_id: int, z: int) -> list[float]:
    zone = engine.map.zones[z]
    owners = [engine.store_owner[s] for s in zone.store_ids]
    n = max(1, len(owners))
    return [zone.population / 500.0, len(owners) / MAX_STORES, sum(o == team_id for o in owners) / MAX_SLOTS,
            sum(o not in (-1, team_id) for o in owners) / n, sum(o == -1 for o in owners) / n]


def _rival_summary(engine: Engine, r: int) -> list[float]:
    scale, team = engine.starting_balance, engine.teams[r]
    bids = engine.public_memory.bids.get(r, [])
    return [team.balance / scale, engine.public_memory.balance_change.get(r, 0) / scale,
            team.total_revenue / scale, len(team.owned_stores) / MAX_SLOTS, min(len(bids), 20) / 20.0,
            sum(bids) / len(bids) / scale if bids else 0.0, max(bids, default=0) / scale]


def _rival(engine: Engine, r: int, memory: RivalMemory, names: dict[int, str]) -> list[float]:
    events = list(engine.public_memory.events.get(r, ()))[-RIVAL_EVENTS:]
    flat_events = [x for e in events for x in e] + [0.0] * (3 * (RIVAL_EVENTS - len(events)))
    return _rival_summary(engine, r) + flat_events + memory.features(names.get(r), engine.starting_balance)


GLOBAL_DIM, SELF_DIM = 13, 5 + 3 * MAX_SLOTS
STORE_DIM, SUPPLIER_DIM, ZONE_DIM = MAX_ZONES + 12, 6, 5
RIVAL_SUMMARY_DIM = 7
RIVAL_DIM = RIVAL_SUMMARY_DIM + 3 * RIVAL_EVENTS + len(RIVAL_STAT_FIELDS) + 1
TOKEN_COUNTS = {"global": 1, "self": 1, "store": MAX_STORES, "supplier": MAX_SUPPLIERS, "zone": MAX_ZONES,
                "rival": MAX_RIVALS}
TOKEN_COUNT = sum(TOKEN_COUNTS.values())
TOKEN_DIM = len(TOKEN_TYPES) + max(GLOBAL_DIM, SELF_DIM, STORE_DIM, SUPPLIER_DIM, ZONE_DIM, RIVAL_DIM)
CONTRACT_DIM = 5
FLAT_DIM = (GLOBAL_DIM + SELF_DIM + MAX_STORES * STORE_DIM + MAX_SUPPLIERS * SUPPLIER_DIM + MAX_ZONES * ZONE_DIM
            + MAX_STORES * MAX_SUPPLIERS * CONTRACT_DIM + MAX_RIVALS * RIVAL_SUMMARY_DIM)


def _contract_block(engine: Engine, team_id: int) -> list[float]:
    team, scale = engine.teams[team_id], engine.starting_balance
    live = _live(team)
    out = []
    for sid in range(MAX_STORES):
        for k in range(MAX_SUPPLIERS):
            cs = [c for c in live if c.store_id == sid and c.supplier_id == k]
            if not cs:
                out += [0.0] * CONTRACT_DIM
                continue
            out += [sum(c.quantity_per_tick for c in cs if c.status == "ACTIVE") / 500.0,
                    sum(c.quantity_per_tick for c in cs if c.status == "QUEUED") / 500.0,
                    min(max(0, c.end_tick - engine.tick) for c in cs) / engine.playing_ticks,
                    max(max(0, c.end_tick - engine.tick) for c in cs) / engine.playing_ticks,
                    sum(c.cancellation_value(engine.tick, engine.rules.contract_cancel_penalty_percent) for c in cs) / scale]
    return out


def encode(engine: Engine, team_id: int, memory: Optional[RivalMemory] = None,
           names: Optional[dict[int, str]] = None) -> Observation:
    """`names` maps team id -> public teamName, for cross-game rival memory."""
    check_caps(engine)
    memory, names = memory or RivalMemory(), names or {}
    m = engine.map
    groups = {
        "global": [_global(engine)],
        "self": [_self(engine, team_id)],
        "store": [_store(engine, team_id, s) for s in range(len(m.stores))],
        "supplier": [_supplier(engine, team_id, k) for k in range(len(m.suppliers))],
        "zone": [_zone(engine, team_id, z) for z in range(len(m.zones))],
        "rival": [_rival(engine, r, memory, names) for r in _rivals(engine, team_id)],
    }
    tokens, mask = [], []
    for t, kind in enumerate(TOKEN_TYPES):
        onehot = [float(i == t) for i in range(len(TOKEN_TYPES))]
        rows = groups[kind]
        for i in range(TOKEN_COUNTS[kind]):
            if i < len(rows):
                row = onehot + rows[i]
                tokens.append(row + [0.0] * (TOKEN_DIM - len(row)))
                mask.append(True)
            else:
                tokens.append([0.0] * TOKEN_DIM)
                mask.append(False)

    def padded(rows, count, dim):
        return [x for r in rows for x in r] + [0.0] * (dim * (count - len(rows)))

    flat = (groups["global"][0] + groups["self"][0]
            + padded(groups["store"], MAX_STORES, STORE_DIM)
            + padded(groups["supplier"], MAX_SUPPLIERS, SUPPLIER_DIM)
            + padded(groups["zone"], MAX_ZONES, ZONE_DIM)
            + _contract_block(engine, team_id)
            + padded([_rival_summary(engine, r) for r in _rivals(engine, team_id)], MAX_RIVALS, RIVAL_SUMMARY_DIM))
    assert len(flat) == FLAT_DIM, (len(flat), FLAT_DIM)
    return Observation(flat, tokens, mask)


# ---------------------------------------------------------------------- actions

def _min_legal_bid(engine: Engine, auction) -> int:
    high = auction.high_bid
    return max(engine.rules.auction_min_bid, high.amount + 1 if high else engine.rules.auction_min_bid)


def bid_amounts(engine: Engine, team_id: int, store_id: int) -> list[Optional[int]]:
    """Amount per bid choice for this store; None = illegal (the mask)."""
    out: list[Optional[int]] = [None] * N_BID
    auction = engine.round_for_store(store_id) if engine.phase == AUCTION else None
    team = engine.teams[team_id]
    if auction is None or engine.now_ms >= auction.ends_at_ms or team.disqualified:
        return out
    if len(team.owned_stores) >= engine.max_stores_per_team:
        return out
    if auction.high_bid and auction.high_bid.team_id == team_id:
        return out
    last = engine._last_bid_attempt.get(team_id)  # noqa: SLF001
    if last is not None and engine.now_ms - last < engine.rules.auction_bid_cooldown_ms:
        return out
    low = _min_legal_bid(engine, auction)
    cap = min(team.balance, engine.rules.auction_max_bid)
    ref = auction.high_bid.amount if auction.high_bid else max(low, BID_REF_FLOOR)
    wanted = [low] + [math.ceil(ref * f) for f in BID_RAISES] + [int(team.balance * f) for f in BID_CASH]
    for i, w in enumerate(wanted, start=1):
        amount = max(low, w)
        out[i] = amount if amount <= cap else None
    return out


def auction_masks(engine: Engine, team_id: int) -> dict[str, list[bool]]:
    """Store mask; the bid mask follows from the sampled store via bid_amounts."""
    store = [False] * MAX_STORES
    for sid in range(len(engine.map.stores)):
        store[sid] = any(a is not None for a in bid_amounts(engine, team_id, sid))
    return {"store": store}


def bid_mask(engine: Engine, team_id: int, store_id: int) -> list[bool]:
    amounts = bid_amounts(engine, team_id, store_id)
    return [True] + [a is not None for a in amounts[1:]]


def apply_auction(engine: Engine, team_id: int, store_id: int, bid_choice: int) -> Optional[bool]:
    """Submits the chosen bid. None = pass or illegal choice (nothing sent)."""
    if bid_choice == BID_PASS:
        return None
    amount = bid_amounts(engine, team_id, store_id)[bid_choice]
    if amount is None:
        return None
    return engine.submit_bid(team_id, engine.round_for_store(store_id).id, amount)


_PRICE_TABLES: dict = {}


def _price_table(R: float) -> list[int]:
    t = _PRICE_TABLES.get(R)
    if t is None:
        top = math.ceil(R) - 1
        t = _PRICE_TABLES[R] = [max(1, top - 2 * i) for i in range(SHIELD)]
    return t


def price_for(engine: Engine, choice: int) -> int:
    if choice == SHIELD:
        return math.ceil(reservation_price(engine))
    top = math.ceil(reservation_price(engine)) - 1
    return max(1, top - 2 * choice)


def _duration(engine: Engine, choice: int) -> int:
    return min(engine.max_duration_ticks(), max(2, java_round(DURATION_FRACTIONS[choice] * engine.max_duration_ticks())))


def _quantity_top(engine: Engine, store_id: int, supplier_id: int) -> int:
    """Shelf, capped by the supplier's free capacity (public usedCapacity): larger orders sit QUEUED."""
    s = engine.map.suppliers[supplier_id]
    free = s.capacity_per_tick - engine.supplier_used_capacity[supplier_id]
    return max(1, min(engine.map.stores[store_id].shelf_capacity, free if free > 0 else s.capacity_per_tick))


def _quantity(engine: Engine, store_id: int, supplier_id: int, choice: int) -> int:
    return max(1, int(QTY_FRACTIONS[choice] * _quantity_top(engine, store_id, supplier_id)))


def playing_masks(engine: Engine, team_id: int, store_id: int) -> dict[str, list[bool]]:
    team = engine.teams[team_id]
    live = _live(team)
    can_sign = (engine.phase == PLAYING and engine.max_duration_ticks() >= 2
                and len(live) < engine.rules.max_live_contracts_per_team
                and len(team.contracts) < engine.rules.max_contracts_per_team)
    supplier = [False] * MAX_SUPPLIERS
    for k, s in enumerate(engine.map.suppliers):
        supplier[k] = can_sign and s.price_per_unit * 2 <= team.balance  # one unit for the shortest contract
    return {"price": [True] * N_PRICE,
            "contract": [True, any(supplier), any(c.store_id == store_id for c in live)],
            "supplier": supplier,
            "markup": [True] * N_MARKUP,
            "quantity": [True] * len(QTY_FRACTIONS),
            "duration": [True] * len(DURATION_FRACTIONS)}


def apply_playing(engine: Engine, team_id: int, store_id: int, action: dict) -> dict:
    """Sets the price, then signs or cancels. Quantity is reduced only as far as cash requires (a server rule)."""
    result = {"price": engine.set_price(team_id, store_id, price_for(engine, action["price"])), "contract": None}
    team = engine.teams[team_id]
    if action["contract"] == CONTRACT_SIGN:
        k = action["supplier"]
        if k >= len(engine.map.suppliers):
            return result
        offered = engine.map.suppliers[k].price_per_unit + action["markup"]
        duration = _duration(engine, action["duration"])
        qty = min(_quantity(engine, store_id, k, action["quantity"]), team.balance // (offered * duration))
        if qty >= 1:
            result["contract"] = engine.sign_contract(team_id, store_id, k, qty, offered, duration)
    elif action["contract"] == CONTRACT_CANCEL:
        live = [c for c in _live(team) if c.store_id == store_id]
        if live:
            result["contract"] = engine.cancel_contract(team_id, min(live, key=lambda c: (c.end_tick, c.id)).id)
    return result


# --------------------------------------------------------------------- recorder

def _nearest(values, target) -> int:
    return min(range(len(values)), key=lambda i: (abs(values[i] - target), i))


def auction_action_from_bid(engine: Engine, team_id: int, store_id: Optional[int], amount: Optional[int]):
    """Interface auction action for a rule bot's (store, amount): the cheapest legal grid point >= amount
    (a lower bid would lose the snipe), else the highest legal one. Returns (action, error)."""
    if store_id is None or amount is None:
        return {"store": 0, "bid": BID_PASS}, 0.0
    amounts = bid_amounts(engine, team_id, store_id)
    legal = [(i, a) for i, a in enumerate(amounts) if a is not None]
    if not legal:
        return {"store": store_id, "bid": BID_PASS}, 1.0
    above = [x for x in legal if x[1] >= amount]
    i, a = min(above, key=lambda x: (x[1], x[0])) if above else max(legal, key=lambda x: (x[1], -x[0]))
    return {"store": store_id, "bid": i}, abs(a - amount) / max(1, amount)


class _Capture:
    """Records a bot's playing calls without executing them."""

    def __init__(self, engine: Engine, team_id: int):
        self.engine, self.team_id = engine, team_id
        self.prices: dict[int, int] = {}
        self.signs: list[tuple] = []
        self.cancels: list[int] = []
        self._fake_id = 10 ** 12

    def __enter__(self):
        e = self.engine
        self._saved = (e.set_price, e.sign_contract, e.cancel_contract)

        def set_price(team_id, store_id, price):
            if team_id != self.team_id:
                return self._saved[0](team_id, store_id, price)
            self.prices[store_id] = price
            return True

        def sign_contract(team_id, store_id, supplier_id, qty, offered, duration):
            if team_id != self.team_id:
                return self._saved[1](team_id, store_id, supplier_id, qty, offered, duration)
            self.signs.append((store_id, supplier_id, qty, offered, duration))
            self._fake_id += 1
            return self._fake_id

        def cancel_contract(team_id, contract_id):
            if team_id != self.team_id:
                return self._saved[2](team_id, contract_id)
            self.cancels.append(contract_id)
            return 0

        e.set_price, e.sign_contract, e.cancel_contract = set_price, sign_contract, cancel_contract
        return self

    def __exit__(self, *exc):
        for name in ("set_price", "sign_contract", "cancel_contract"):
            del self.engine.__dict__[name]  # back to the class methods
        return False


def capture_playing(engine: Engine, team_id: int, bot) -> tuple[dict[int, dict], float]:
    """Runs bot.act_playing without effect and converts its calls to one action per owned store.

    Returns ({store_id: action}, conversion_error); error counts unmatched calls
    and relative distance of each converted value.
    """
    with _Capture(engine, team_id) as cap:
        bot.act_playing(engine)
    team = engine.teams[team_id]
    prices = _price_table(reservation_price(engine))
    reservation = reservation_price(engine)
    actions, errors, calls = {}, 0.0, 0
    for sid in sorted(team.owned_stores):
        target = cap.prices.get(sid, engine.store_price[sid] or prices[0])
        shield = target >= reservation  # any price at or above R has zero demand
        p = SHIELD if shield else _nearest(prices, target)
        if sid in cap.prices:
            calls += 1
            errors += 0.0 if shield else abs(prices[p] - target) / max(1, target)
        action = {"price": p, "contract": CONTRACT_NONE, "supplier": 0, "markup": 0, "quantity": 0, "duration": 0}
        signs = [s for s in cap.signs if s[0] == sid]
        cancels = [c for c in cap.cancels if c in team.contracts and team.contracts[c].store_id == sid]
        if signs:
            _, k, qty, offered, duration = signs[0]
            s = engine.map.suppliers[k]
            top = _quantity_top(engine, sid, k)
            durations = [_duration(engine, i) for i in range(len(DURATION_FRACTIONS))]
            markup = min(N_MARKUP - 1, max(0, offered - s.price_per_unit))
            sizes = [max(1, int(f * top)) for f in QTY_FRACTIONS]
            # Round down: a larger order than the bot's may not fit the supplier and sit QUEUED.
            q = max((i for i, v in enumerate(sizes) if v <= qty), default=0)
            d = _nearest(durations, duration)
            action.update(contract=CONTRACT_SIGN, supplier=k, markup=markup, quantity=q, duration=d)
            calls += 1
            errors += (abs(s.price_per_unit + markup - offered) / offered + abs(max(1, int(QTY_FRACTIONS[q] * top)) - qty) / qty
                       + abs(durations[d] - duration) / duration) / 3
            calls += len(signs) - 1 + len(cancels)
            errors += len(signs) - 1 + len(cancels)
        elif cancels:
            action["contract"] = CONTRACT_CANCEL
            calls += len(cancels)
            errors += len(cancels) - 1
        actions[sid] = action
    stray = len([s for s in cap.signs if s[0] not in team.owned_stores]) + len(
        [p for p in cap.prices if p not in team.owned_stores])
    return actions, (errors + stray) / max(1, calls + stray)


class InterfaceBot:
    """Plays a rule bot through the interface: its decisions are converted to v1 actions, then applied.

    Used to check that the action space can express the bot (replay test) and,
    with `on_record`, to produce imitation data (observation, action, mask).
    """

    def __init__(self, bot, on_record=None):
        self.bot, self.team_id, self.on_record = bot, bot.team_id, on_record
        self.errors: list[float] = []

    def decide_auction(self, engine: Engine):
        sid, amount = self.bot.decide_auction(engine)
        action, err = auction_action_from_bid(engine, self.team_id, sid, amount)
        self.errors.append(err)
        if self.on_record:
            self.on_record("auction", engine, self.team_id, action)
        if action["bid"] == BID_PASS:
            return sid, None
        return action["store"], bid_amounts(engine, self.team_id, action["store"])[action["bid"]]

    def act_playing(self, engine: Engine) -> None:
        actions, err = capture_playing(engine, self.team_id, self.bot)
        self.errors.append(err)
        for sid, action in actions.items():
            if self.on_record:
                self.on_record("playing", engine, self.team_id, {"store": sid, **action})
            apply_playing(engine, self.team_id, sid, action)
