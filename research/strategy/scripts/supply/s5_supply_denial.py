"""S5 - supply denial ("hog the cheapest supplier") cost vs damage (hypothesis 3).

Analytical bound + simulation. Team 0 runs the recommended policy
(CANCEL + split + premium 1) and additionally grabs ALL visible free capacity
of the cheapest supplier(s) every tick with extra contracts delivered to its
own store (they overflow -> discarded). We compare team 0's net worth and the
best / mean rival net worth against the same world without hogging.
"""
from __future__ import annotations

import statistics
from dataclasses import replace

import s4_policy_sim as m
from common import max_duration


class HogAgent(m.Agent):
    hog_suppliers = 1  # how many of the cheapest suppliers to hog

    def act(self, eng, pending_used):
        super().act(eng, pending_used)
        team = eng.teams[self.tid]
        if eng.tick + 2 > eng.playing_ticks or not team.owned_stores:
            return
        sid = min(team.owned_stores)
        d = max_duration(eng.playing_ticks)
        for s in sorted(eng.map.suppliers, key=lambda s: (s.price_per_unit, s.id))[:self.hog_suppliers]:
            free = s.capacity_per_tick - eng.supplier_used_capacity[s.id] - pending_used[s.id]
            if free > 0:
                cid = eng.sign_contract(self.tid, sid, s.id, free, s.price_per_unit + 1, d)
                if cid is not None:
                    pending_used[s.id] += free


def play(me, rival, rot, hog, seed, T=50):
    orig = m.Agent
    gm = m.load_map()
    owners = m.owners_for(rot, gm)
    eng = m.make_engine(playing_ticks=T, owners=owners)
    for sid, t in owners.items():
        eng.set_price(t, sid, m.PRICE)
    import random
    rng = random.Random(seed)
    first = HogAgent(0, me, rng) if hog else m.Agent(0, me, rng)
    agents = [first] + [m.Agent(t, rival, rng) for t in range(1, 8)]
    while eng.phase == "PLAYING":
        order = agents[:]
        rng.shuffle(order)
        for a in order:
            a.act(eng, [0] * len(eng.map.suppliers))
        eng.step_tick()
    nws = [eng.net_worth(t) for t in range(8)]
    return nws


def main():
    print("=== S5.a  Analytical: cost of denying 1 unit-tick of Sandfire (18) capacity ===")
    for name, cpu in (("cancel cycle (1.133x)", 18 * 3.4 / 3), ("hold (1.25x)", 18 * 1.25)):
        print(f"  {name}: you pay {cpu:.2f} per hogged unit-tick, goods overflow -> value 0")
    print("  damage to a displaced rival unit-tick: substitution to next free supplier = +1 (Mirage 19)"
          " ... +4 (Lantern 22) ... +5 (Amber 23)")
    print("  => damage/cost <= 5/20.4 = 0.25, and the damage is split over 7 rivals.\n")

    base_pol = m.Policy()
    me = replace(base_pol, mode="cancel", split=True, premium=1)
    for rivals_name, rival in (("rivals=baseline HOLD", base_pol), ("rivals=CANCEL+split+premium1", me)):
        for hog_n in (1, 2):
            HogAgent.hog_suppliers = hog_n
            dm, dbest, dmean = [], [], []
            for seed in (0, 1):
                for rot in range(8):
                    a = play(me, rival, rot, False, seed)
                    b = play(me, rival, rot, True, seed)
                    dm.append(b[0] - a[0])
                    dbest.append(max(b[1:]) - max(a[1:]))
                    dmean.append(statistics.mean(b[1:]) - statistics.mean(a[1:]))
            print(f"=== S5.b  {rivals_name}, hog cheapest {hog_n} supplier(s) ===")
            print(f"  my dNW {statistics.mean(dm):>+9.0f}   best rival dNW {statistics.mean(dbest):>+9.0f}   "
                  f"mean rival dNW {statistics.mean(dmean):>+9.0f}   -> my margin vs best rival changes by "
                  f"{statistics.mean(dm) - statistics.mean(dbest):>+9.0f}")


if __name__ == "__main__":
    main()
