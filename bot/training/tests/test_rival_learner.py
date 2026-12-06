"""Synthetic deterministic rivals against RivalLearner (run on Colab: pytest)."""
import json

from bot.training.rival_learner import RivalLearner

VALUES = {1: 1000, 2: 2000, 3: 3000, 4: 1500, 5: 2500}


def auction(L, caps, step=10, late=None, order=None):
    """caps: {team: fn(value)->cap}. Incremental ascending auction, each round one store."""
    late = late or {}
    for rnd, (sid, v) in enumerate(VALUES.items()):
        L.note_value(sid, v)
        price, leader = 0, None
        while True:
            moved = False
            for tid, f in caps.items():
                nxt = price + step
                if tid != leader and nxt <= f(v):
                    price, leader, moved = nxt, tid, True
                    L.on_bid(tid, sid, nxt, 200 if late.get(tid) else 8000, rnd)
            if not moved:
                break
        L.on_round_close(sid, leader, price, rnd)


def test_fixed_cap():
    L = RivalLearner(0)
    auction(L, {1: lambda v: 800, 2: lambda v: 500, 3: lambda v: 5000})  # 3 always wins: 1 and 2 stop at their caps
    cap, conf = L.cap_estimate(2)
    assert 480 <= cap <= 500 and conf > 0.5
    assert 780 <= L.predicted_cap(1, 5000) <= 800   # fixed: ignores store value
    assert L.bid_step(1) == 10


def test_value_proportional():
    L = RivalLearner(0)
    auction(L, {1: lambda v: 0.6 * v, 2: lambda v: 0.3 * v, 3: lambda v: 5 * v})
    assert abs(L.predicted_cap(1, 4000) - 2400) < 150   # extrapolates to unseen value
    assert abs(L.predicted_cap(2, 4000) - 1200) < 150


def test_late_sniper():
    L = RivalLearner(0)
    auction(L, {1: lambda v: 900, 2: lambda v: 700}, late={1: True})
    assert L.late_bidder(1) and not L.late_bidder(2)


def test_few_observations_low_confidence():
    L = RivalLearner(0)
    assert L.cap_estimate(7) == (0.0, 0.0)
    L.on_bid(7, 1, 300, 5000, 0)
    cap, conf = L.cap_estimate(7)
    assert cap >= 300 and conf < 0.2
    L.on_round_close(1, 0, 310, 0)
    c1 = L.cap_estimate(7)[1]
    for r in range(1, 6):
        L.on_bid(7, 1, 300, 5000, r); L.on_round_close(1, 0, 310, r)
    assert L.cap_estimate(7)[1] > c1


def test_ownership_and_cash_limit():
    L = RivalLearner(0)
    auction(L, {1: lambda v: 800})
    L.on_tick(1, {1: {"stores": [1, 2], "prices": {}, "stock": {}, "balance": 600}})
    assert L.done_bidding(1)
    assert L.predicted_cap(1, 1000) <= 600


def feed(L, fn, ticks=10):
    for t in range(ticks):
        mine = 30 + (t % 4) * 3
        L.on_tick(t, {0: {"stores": [9], "prices": {9: mine}},
                      1: {"stores": [1], "prices": {1: fn(mine, t)}, "stock": {1: 0 if t % 2 else 5}, "balance": None}})


def test_fixed_price_and_stockout():
    L = RivalLearner(0)
    feed(L, lambda m, t: 40)
    assert L.price_rule(1) == {"kind": "fixed", "value": 40.0}
    assert L.stockout_rate(1) == 0.5


def test_undercutter():
    L = RivalLearner(0)
    feed(L, lambda m, t: m - 2)
    r = L.price_rule(1)
    assert r["kind"] == "undercut" and abs(r["value"] + 2) < 0.01


def test_unknown_and_persistence():
    L = RivalLearner(0)
    feed(L, lambda m, t: 20 + (t * 7) % 23)
    assert L.price_rule(1)["kind"] == "unknown"
    auction(L, {1: lambda v: 0.5 * v})
    L2 = RivalLearner.from_dict(json.loads(json.dumps(L.to_dict())))
    assert L2.cap_estimate(1) == L.cap_estimate(1)
    assert L2.predicted_cap(1, 4000) == L.predicted_cap(1, 4000)
    assert L2.stockout_rate(1) == L.stockout_rate(1)
