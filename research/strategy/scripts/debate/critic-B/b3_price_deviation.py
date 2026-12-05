"""Critic B / test 1: price level inside doc 03's full-game supply world (real contracts,
real queue, 8 teams x 2 stores, contested zones, ratings move).  Team 0 sets its own
constant price P_me; rivals use P_riv.  All teams use the same supply policy, so only
price differs.  Effective unit cost is endogenous (contracts, refunds, overflow).
Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply" python b3_price_deviation.py
"""
import math
import random
import statistics
from dataclasses import replace
import b1_supply_at_price as b1
s4 = b1.s4
from common import make_engine, load_map, GameRules
from bot.training.simulator.rules import java_round


class PricedAgent(b1.OrderedAgent):
    def __init__(self, tid, pol, rng, order, price):
        super().__init__(tid, pol, rng, order)
        self.price = price

    def forecast(self, eng, sid):
        R = 3 * eng.map.avg_wholesale_cost
        tot = 0
        for zid in eng.map.stores[sid].zone_ids:
            z = eng.map.zones[zid]
            el = [s for s in z.store_ids if eng.store_owner[s] != -1]
            rs = sum(eng.store_rating[s] for s in el)
            cust = java_round(z.population * eng.store_rating[sid] / rs)
            tot += java_round(java_round(cust * 1.5) * max(0.0, 1 - self.price / R))
        return tot


def play(pol_me, pol_riv, p_me, p_riv, rot, seed, order_me="ladder", order_riv="ladder", T=50):
    gm = load_map()
    owners = s4.owners_for(rot, gm)
    eng = make_engine(playing_ticks=T, owners=owners, starting_balance=100_000, rules=GameRules())
    for sid, t in owners.items():
        eng.set_price(t, sid, p_me if t == 0 else p_riv)
    rng = random.Random(seed)
    agents = [PricedAgent(0, pol_me, rng, order_me, p_me)] + [PricedAgent(t, pol_riv, rng, order_riv, p_riv) for t in range(1, 8)]
    while eng.phase == "PLAYING":
        o = agents[:]
        rng.shuffle(o)
        for a in o:
            a.act(eng, [0] * len(eng.map.suppliers))
        eng.step_tick()
    r = [eng.store_rating[s] for s, t in owners.items() if t == 0]
    return eng.net_worth(0), statistics.mean(r)


def main():
    B = s4.Policy()
    CAN = replace(B, mode="cancel", split=True)
    for label, pol, order in (("rivals+me baseline HOLD ladder", B, "ladder"), ("rivals+me CANCEL+split nocheap", CAN, "nocheap")):
        for p_riv in (33, 44):
            print(f"#### supply={label}; rivals price {p_riv}")
            ref = None
            for p_me in (33, 38, 40, 42, 44, 46, 50):
                nws, rs = [], []
                for seed in (0, 1, 2):
                    for rot in range(8):
                        nw, r = play(pol, pol, p_me, p_riv, rot, seed, order, order)
                        nws.append(nw); rs.append(r)
                m = statistics.mean(nws)
                if p_me == p_riv:
                    ref = m
                print(f"  me@{p_me}: NW {m:>9.0f}  min {min(nws):>8.0f}  final rating {statistics.mean(rs):.2f}")
            print(f"  (reference me@{p_riv} = {ref:.0f})")


if __name__ == "__main__":
    main()
