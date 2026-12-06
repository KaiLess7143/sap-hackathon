"""Price and stock decided by trees learned from the best teams of real games (openspec/changes/
catalog-strategies, real-field/clones/tree.py). The auction is ApexBot's: one game has only 40 rounds,
too few to learn a tree from."""
from __future__ import annotations

import json
import math
from pathlib import Path

from .apex_bot import _customers_for_rating, _willing
from .engine import Engine
from .learner_bot import LearnerBot

FILE = (Path(__file__).resolve().parents[3]
        / "openspec/changes/catalog-strategies/real-field/clones/results/tree.json")
_FORESTS: dict = {}


def _predict(target: str, x: tuple) -> float:
    if not _FORESTS:
        _FORESTS.update(json.loads(FILE.read_text()))
    total = 0.0
    for tree in _FORESTS[target]:
        while len(tree) > 1:
            tree = tree[2] if x[tree[0]] <= tree[1] else tree[3]
        total += tree[0]
    return total / len(_FORESTS[target])


class TreeBot(LearnerBot):
    def __init__(self, team_id: int, parts: tuple = ("price", "cover"), **over):
        super().__init__(team_id, {"price_mode": "level", "supply_mode": "cover" if "cover" in parts else "apex",
                                   "refill": 1.0}, **over)
        self.parts = parts
        self._features: dict[int, tuple] = {}

    def decide_auction(self, engine: Engine):
        return self.apex.decide_auction(engine)

    def _look(self, engine: Engine, sid: int, customers: list[int]) -> tuple:
        """The inputs of tree.py, in its order."""
        t, T, R = engine.tick, engine.playing_ticks, engine._reservation_price
        demand = _willing(engine, customers, engine.store_price[sid])
        if demand <= 0:
            demand = max(1, _willing(engine, customers, int(0.5 * R)))
        if not self._values:
            self._values = {s.id: self._value(engine, s.id) for s in engine.map.stores if s.zone_ids}
        zones = set(engine.map.stores[sid].zone_ids)
        rivals = sum(1 for s in engine.map.stores
                     if s.id != sid and zones & set(s.zone_ids) and engine.store_owner[s.id] not in (-1, self.team_id))
        return (t / T, min(100, T - t), engine.store_rating[sid], min(6.0, engine.store_stock[sid] / demand),
                demand / engine.map.stores[sid].shelf_capacity, self._values[sid] / max(self._values.values()),
                rivals, len(engine.teams[self.team_id].owned_stores))

    def _level(self, engine: Engine, sid: int, customers: list[int], available: int) -> tuple[int, int]:
        x = self._features[sid] = self._look(engine, sid, customers)
        if "price" not in self.parts:
            _, target = self.apex._choose_price(engine, sid, customers, float(engine._min_supplier_price),
                                                max(1, available))
        else:
            target = _predict("price", x) * engine._reservation_price
        R = engine._reservation_price
        target = int(max(math.ceil(engine._min_supplier_price * 1.12), min(math.ceil(R) - 1, round(target))))
        price = target
        if available <= 0:
            price = math.ceil(R)
        elif available < 0.75 * _willing(engine, customers, target):
            while price < math.ceil(R) and _willing(engine, customers, price) > available:
                price += 1
        return int(price), target

    def _cover_supply(self, engine: Engine, sid: int, demand: int, price: int, reserved: list[int]) -> None:
        self.g["cover"] = _predict("cover", self._features[sid])
        super()._cover_supply(engine, sid, demand, price, reserved)
