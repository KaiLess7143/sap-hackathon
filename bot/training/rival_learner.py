"""Online rival model for live play and simulator bots (openspec catalog-strategies/notes/counter-learner.md).

Pure python, stdlib only. Feed it public observations; ask for caps, raise step,
sniping, pricing rule and stockouts per rival team. Few observations give low
confidence and a conservative estimate; confidence grows with evidence.
The older crude reader (`read_rivals` in simulator/rival_styles.py: "any bid > 15% of start = rich rival")
is a special case of cap_estimate; this class replaces it for per-team decisions.
"""
from __future__ import annotations

from statistics import median, pstdev, mean

LATE_MS = 1000       # "late bidder" = bids inside the last second
MAX_SERIES = 60      # ticks of price history kept per store


def _cv(xs):
    m = mean(xs)
    return pstdev(xs) / m if len(xs) > 1 and m > 0 else 0.0


class _Team:
    def __init__(self):
        self.bids = 0
        self.late = 0
        self.raises: list[float] = []
        self.obs: list[list] = []        # [cap, value|None, tight(0/1)] one per closed round
        self.max_bid = 0.0
        self.won = 0
        self.stores = 0                  # last seen owned count
        self.balance = None
        self.series: dict[str, list] = {}  # store -> [[price, ref|None, cost|None], ...]
        self.stock_ticks = 0
        self.stock_zero = 0


class RivalLearner:
    def __init__(self, my_team_id, max_stores: int = 2):
        self.me = my_team_id
        self.max_stores = max_stores
        self.teams: dict[int, _Team] = {}
        self.rounds: dict[tuple, dict] = {}   # (round_idx, store) -> {"high": amount, "bids": {team: last}}
        self.values: dict[int, float] = {}    # store -> value, set via note_value (extra, optional)

    def _t(self, team_id) -> _Team:
        return self.teams.setdefault(team_id, _Team())

    def note_value(self, store_id, value):
        """Optional: store value so value-proportional caps can be detected."""
        self.values[store_id] = float(value)

    # ---------------------------------------------------------------- auction
    def on_bid(self, team_id, store_id, amount, t_ms_before_deadline, round_idx):
        if team_id == self.me:
            r = self.rounds.setdefault((round_idx, store_id), {"high": 0.0, "bids": {}})
            r["high"] = max(r["high"], amount)
            return
        t = self._t(team_id)
        r = self.rounds.setdefault((round_idx, store_id), {"high": 0.0, "bids": {}})
        t.bids += 1
        t.late += t_ms_before_deadline is not None and t_ms_before_deadline <= LATE_MS
        if r["high"] > 0 and amount > r["high"]:
            t.raises.append(amount - r["high"])
        r["high"] = max(r["high"], amount)
        r["bids"][team_id] = max(r["bids"].get(team_id, 0.0), amount)
        t.max_bid = max(t.max_bid, amount)

    def on_round_close(self, store_id, winner_team_id, price, round_idx):
        r = self.rounds.pop((round_idx, store_id), None)
        if r is None:
            return
        value = self.values.get(store_id)
        for tid, last in r["bids"].items():
            t = self._t(tid)
            if tid == winner_team_id:
                t.won += 1
                t.obs.append([max(price, last), value, 0])   # cap >= price: lower bound only
            else:
                t.obs.append([last, value, 1])               # stopped raising: cap ~ last bid

    # ---------------------------------------------------------------- playing
    def on_tick(self, tick, rivals):
        mine = [p for p in (rivals.get(self.me, {}).get("prices") or {}).values()]
        for tid, info in rivals.items():
            if tid == self.me:
                continue
            t = self._t(tid)
            t.stores = len(info.get("stores") or [])
            if info.get("balance") is not None:
                t.balance = info["balance"]
            others = mine + [p for o, i in rivals.items() if o not in (tid, self.me)
                             for p in (i.get("prices") or {}).values()]
            ref = min(others) if others else None
            cost = info.get("cost") or {}
            for sid, p in (info.get("prices") or {}).items():
                s = t.series.setdefault(str(sid), [])
                s.append([p, ref, cost.get(sid)])
                del s[:-MAX_SERIES]
            for q in (info.get("stock") or {}).values():
                t.stock_ticks += 1
                t.stock_zero += q <= 0

    # ---------------------------------------------------------------- queries
    def done_bidding(self, team_id) -> bool:
        """Owns the max number of stores: its silence says nothing about its cap."""
        return self._t(team_id).stores >= self.max_stores

    def _model(self, team_id):
        """-> (kind, level, confidence); kind 'prop' (level=ratio of store value) or 'fixed' (level=cap)."""
        t = self._t(team_id)
        if not t.obs:
            if t.max_bid:
                return "fixed", t.max_bid * 1.2, 0.1   # only open bids seen: pad, a lower bound
            return "fixed", 0.0, 0.0
        tight = [o for o in t.obs if o[2]]
        n_eff = len(tight) + 0.5 * (len(t.obs) - len(tight))
        valued = [o for o in t.obs if o[1]]
        if len(valued) >= 3:
            ratios = [o[0] / o[1] for o in valued]
            caps = [o[0] for o in valued]
            if _cv(ratios) < 0.25 and _cv(ratios) < 0.6 * _cv(caps):
                tr = [o[0] / o[1] for o in valued if o[2]] or ratios
                lbs = [o[0] / o[1] for o in valued if not o[2]]
                level = max([median(tr)] + lbs)
                return "prop", level, n_eff / (n_eff + 2) / (1 + _cv(ratios))
        level = max(o[0] for o in t.obs)   # every observation is a lower bound on the cap
        return "fixed", level, n_eff / (n_eff + 2) / (1 + _cv([o[0] for o in tight] or [level]))

    def cap_estimate(self, team_id):
        kind, level, conf = self._model(team_id)
        if kind == "prop":
            vals = list(self.values.values())
            return level * (median(vals) if vals else 0.0), conf
        return level, conf

    def predicted_cap(self, team_id, store_value) -> float:
        kind, level, _ = self._model(team_id)
        cap = level * store_value if kind == "prop" else level
        bal = self._t(team_id).balance
        return min(cap, bal) if bal is not None and cap else cap   # cash-limited rivals

    def bid_step(self, team_id) -> float:
        r = self._t(team_id).raises
        return float(median(r)) if r else 1.0

    def late_bidder(self, team_id) -> bool:
        t = self._t(team_id)
        return t.bids >= 2 and t.late / t.bids >= 0.5

    def price_rule(self, team_id) -> dict:
        unknown = {"kind": "unknown", "value": 0.0}
        rows = [r for s in self._t(team_id).series.values() for r in s]
        if len(rows) < 3:
            return unknown
        prices = [r[0] for r in rows]
        if pstdev(prices) <= 0.5:
            return {"kind": "fixed", "value": float(mean(prices))}
        costed = [r for r in rows if r[2]]
        if len(costed) >= 3 and _cv([r[0] / r[2] for r in costed]) < 0.05:
            return {"kind": "cost_plus", "value": float(mean(r[0] / r[2] for r in costed))}
        offs = [r[0] - r[1] for r in rows if r[1] is not None]
        if len(offs) >= 3 and pstdev(offs) <= 0.75 and pstdev(offs) < 0.5 * pstdev(prices):
            return {"kind": "undercut", "value": float(mean(offs))}
        return unknown

    def stockout_rate(self, team_id) -> float:
        t = self._t(team_id)
        return t.stock_zero / t.stock_ticks if t.stock_ticks else 0.0

    # ---------------------------------------------------------------- persistence
    def to_dict(self):
        return {"me": self.me, "max_stores": self.max_stores, "values": {str(k): v for k, v in self.values.items()},
                "teams": {str(k): t.__dict__ for k, t in self.teams.items()}}

    @classmethod
    def from_dict(cls, d):
        o = cls(d["me"], d.get("max_stores", 2))
        o.values = {int(k) if k.lstrip("-").isdigit() else k: v for k, v in d.get("values", {}).items()}
        for k, v in d.get("teams", {}).items():
            t = _Team()
            t.__dict__.update(v)
            o.teams[int(k) if k.lstrip("-").isdigit() else k] = t
        return o
