"""`counter`: Winner (the strongest bot at 500 ticks) plus a rival learner in the auction.

Differences from Winner (each is a CFG switch so the eval can ablate it):
- learn: feeds every public bid / round result to RivalLearner and, when the current leader's cap is known
  with enough confidence, bids just above it (cap*(1+margin)+pad) instead of a +step_frac raise.
Also holds playbot_naive / playbot_smart: approximations of the organizers' reference bot (no smart mode exists
upstream; "smart" follows the description: zone-population value, late snipe, cash reserve, defensive prices).
"""
from __future__ import annotations

from bot.training.rival_learner import RivalLearner
from bot.training.simulator.engine import Engine
from bot.training.simulator.live_styles import Winner
from bot.training.simulator.rival_styles import STYLES, CatalogBot


class Counter(Winner):
    CFG = dict(Winner.CFG, step_frac=2.0, learn=False, margin=0.3, pad=3, conf_min=0.6)  # step 2.0: bid the cap (c6: -1.4 rank vs 0.2578)

    def __init__(self, team_id: int, **over):
        super().__init__(team_id, **over)
        self.learner = RivalLearner(team_id)
        self._seen: dict[int, int] = {}
        self._closed: set[int] = set()
        self._noted = False

    def _observe(self, engine: Engine) -> None:
        L = self.learner
        if not self._noted:
            self._noted = True
            for s in engine.map.stores:
                L.note_value(s.id, self._worth(engine, s.id))
        for r in list(engine.auction_rounds.values()):
            n = self._seen.get(r.id, 0)
            for b in r.bids[n:]:
                L.on_bid(b.team_id, r.store_id, b.amount, r.ends_at_ms - b.timestamp_ms, r.id)
            self._seen[r.id] = len(r.bids)
            if r.status == "CLOSED" and r.id not in self._closed:
                self._closed.add(r.id)
                w = r.winner
                L.on_round_close(r.store_id, w[0] if w else -1, w[1] if w else 0, r.id)

    def decide_auction(self, engine: Engine):
        cfg = self.cfg
        if cfg["learn"]:
            self._observe(engine)
        sid, amount = super().decide_auction(engine)
        if not cfg["learn"]:
            return sid, amount
        r = engine.round_for_store(sid)
        high = r.high_bid if r else None
        if amount is None or high is None or high.team_id == self.team_id:
            return sid, amount
        pred = self.learner.predicted_cap(high.team_id, self._worth(engine, sid))
        conf = self.learner.cap_estimate(high.team_id)[1]
        if conf >= cfg["conf_min"] and pred > 0:
            target = int(pred * (1 + cfg["margin"])) + int(cfg["pad"])
            amount = max(high.amount + 1, min(amount, target))
        return sid, amount

    def act_playing(self, engine: Engine) -> None:
        if self.cfg["learn"]:
            self._observe(engine)
        super().act_playing(engine)


class PlaybotNaive(CatalogBot):
    """Reference playbot: bids 0.3 of its balance, prices at 1.2 x cost."""
    CFG = dict(patience=0.0, shade=0.3, max_bid_frac=0.3, timing="open", dnq="none", price_offset=-25,
               shield=False, cycle=False)


class PlaybotSmart(CatalogBot):
    """'Smart' reference: population/multi-zone value, late snipe, cash reserve, defensive prices, stockout shield."""
    CFG = dict(timing="snipe", snipe_ms=1100, shade=0.5, patience=0.5, reserve_frac=0.2, dnq="strong",
               secure_frac=0.7, start_offset=8, price_offset=0, ramp_ticks=30, shield=True, cycle=False,
               buffer=1.15)


STYLES.update({"counter": Counter, "playbot_naive": PlaybotNaive, "playbot_smart": PlaybotSmart})
