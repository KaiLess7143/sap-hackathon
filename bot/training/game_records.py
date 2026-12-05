"""Per-game JSON records for the run journal (RUNS.md section 5). Off unless a records dir is given.

`make(dir, name, specs, seed, lobby)` returns a Recorder, or None when `dir` is falsy, so a
disabled run costs one `if` per step. Game.step calls pre_tick / post_tick / finish.
Schema version 1 (keys of the JSON file):
  seed, lobby, ticks, bots[team] = spec string,
  map{zones[{id,name,population,stores}], stores[{id,name,capacity,zones}], suppliers[], avg_wholesale, reservation},
  auction[{store,end_ms,bids[[team,amount,t_ms,won]],winner,price,outcome}]  (accepted bids only),
  owner[store] = final owning team or -1, net_worth[team][tick-1], price[store][tick-1] (0 = unowned),
  contracts[[id,team,store,supplier,qty,price,duration,submitted,start,cancelled,status]]
    (start -1 = never activated, cancelled -1 = not cancelled; start > submitted means it sat QUEUED),
  final[{team,rank,net_worth,stores,qualified}].
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = 1


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def make(records_dir, name: str, specs: list[str], seed: int, lobby: str | None = None):
    if not records_dir:
        return None
    return Recorder(Path(records_dir) / f"{safe(name)}.json", specs, seed, lobby)


class Recorder:
    def __init__(self, path: Path, specs: list[str], seed: int, lobby: str | None):
        self.path, self.specs, self.seed, self.lobby = path, list(specs), seed, lobby
        self.nw: list[list[int]] = [[] for _ in specs]  # nw[team][tick-1]
        self.price: list[list[int]] | None = None        # price[store][tick-1]
        self.cancel_tick: dict[int, int] = {}
        self.done = False

    def pre_tick(self, e) -> None:
        """After the bots acted, before step_tick: prices in force and contracts cancelled this tick."""
        if self.price is None:
            self.price = [[] for _ in e.store_price]
        for sid, p in enumerate(e.store_price):
            self.price[sid].append(p if e.store_owner[sid] != -1 else 0)
        for team in e.teams.values():
            for c in team.contracts.values():
                if c.status == "CANCELLED" and c.id not in self.cancel_tick:
                    self.cancel_tick[c.id] = e.tick

    def post_tick(self, e) -> None:
        for t in range(len(self.nw)):
            self.nw[t].append(e.net_worth(t))

    def finish(self, e) -> None:
        if self.done:
            return
        self.done = True
        from .tournament.common import breakdown  # late import: common imports the runner chain
        m = e.map
        rounds = []
        for r in sorted(e.auction_rounds.values(), key=lambda r: r.id):
            w = r.winner
            bids = [[b.team_id, b.amount, b.timestamp_ms, int(bool(w) and w == (b.team_id, b.amount))]
                    for b in r.bids]
            rounds.append({"store": r.store_id, "end_ms": r.ends_at_ms, "bids": bids,
                           "winner": w[0] if w else -1, "price": w[1] if w else 0,
                           "outcome": r.win_outcome})
        contracts = []
        for team in e.teams.values():
            for c in team.contracts.values():
                contracts.append([c.id, c.team_id, c.store_id, c.supplier_id, c.quantity_per_tick,
                                  c.offered_price, c.duration_ticks, c.submitted_tick,
                                  -1 if c.start_tick is None else c.start_tick,
                                  self.cancel_tick.get(c.id, -1), c.status])
        final = [{"team": b["team"], "rank": b["rank"], "net_worth": b["net_worth"], "stores": b["stores"],
                  "qualified": b["qualified"]} for b in breakdown(e)]
        doc = {
            "schema": SCHEMA, "seed": self.seed, "lobby": self.lobby, "ticks": e.tick,
            "bots": self.specs,
            "map": {"zones": [{"id": z.id, "name": z.name, "population": z.population, "stores": z.store_ids}
                              for z in m.zones],
                    "stores": [{"id": s.id, "name": s.name, "capacity": s.shelf_capacity, "zones": s.zone_ids}
                               for s in m.stores],
                    "suppliers": [{"id": s.id, "name": s.name, "price": s.price_per_unit,
                                   "capacity": s.capacity_per_tick} for s in m.suppliers],
                    "avg_wholesale": m.avg_wholesale_cost, "reservation": e._reservation_price},
            "auction": rounds, "owner": list(e.store_owner),
            "net_worth": self.nw, "price": self.price or [],
            "contracts": contracts, "final": final,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
