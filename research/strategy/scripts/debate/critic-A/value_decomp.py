"""Critic A, conflict 1: why do doc 01 (114k-400k/store) and doc 05 (35-75k/store)
disagree?  Same forced ownership is played in the validated engine by BOTH
operators (doc 01 = auction/common.Operator, doc 05 = tournament/common.Operator),
so the auction is out of the picture and only the valuation assumptions differ.

Scenarios (T=50, default map, all owners run the same operator):
  mono_alone   : one store, no other team in the game (doc 01 table baseline)
  mono_in_8    : our store has no rival in its zones, but 7 other teams own
                 14 stores elsewhere (supplier capacity contention is real)
  rand_8x2     : 8 teams x 2 stores, uniformly random allocation (16 owned)
  rand_12x2    : 12 teams x 2 stores = all 24 owned (every zone fully shared)
  rand_8x1     : 8 teams x 1 store (patient/naive fields leave many unsold)
Output: mean gross profit per owned store, split by #owned stores in its zones,
plus total pool and average realised sell price / unit cost.

Run:
  source ".../bot/training/.venv/bin/activate"
  PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python value_decomp.py
"""
from __future__ import annotations

import random
import statistics
import sys
from collections import defaultdict

HERE = "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts"
sys.path.insert(0, HERE)
sys.path.insert(0, HERE + "/auction")

import common as A  # doc 01 helpers  # noqa: E402
from bot.training.simulator.engine import PLAYING  # noqa: E402
from tournament.harness import Game, default_map  # noqa: E402
from tournament.strategies import ValueBidder  # noqa: E402

T = 50
M = A.GAME_MAP
N_STORES = len(M.stores)


def zone_count(own: dict[int, int], sid: int) -> int:
    """max over zones of #owned stores in that zone (incl. sid)."""
    return max(sum(1 for s in M.zones[z].store_ids if s in own) for z in M.stores[sid].zone_ids)


def eff_pop(own, sid):
    return sum(M.zones[z].population / sum(1 for s in M.zones[z].store_ids if s in own) for z in M.stores[sid].zone_ids)


def play_doc01(own: dict[int, int], n_teams: int):
    eng = A.make_engine(list(range(n_teams)), T, own)
    ops = [A.Operator(t, A.OperatorCfg(duration_cap=10)) for t in range(n_teams)]
    A.run_playing(eng, ops)
    return {t: eng.net_worth(t) - A.START_CASH for t in range(n_teams)}, eng


def play_doc05(own: dict[int, int], n_teams: int, seed: int):
    g = Game(default_map(), [("value", ValueBidder()) for _ in range(n_teams)], seed=seed, playing_ticks=T)
    e = g.engine
    for sid, t in own.items():
        e.store_owner[sid] = t
        e.teams[t].owned_stores.add(sid)
    e.phase = PLAYING
    e.tick = 0
    g.run_playing()
    return {t: e.net_worth(t) - 100_000 for t in range(n_teams)}, e


def scenario_own(kind: str, rng: random.Random):
    ids = list(range(N_STORES))
    if kind == "rand_8x2":
        pick = rng.sample(ids, 16)
        return {s: i // 2 for i, s in enumerate(pick)}, 8
    if kind == "rand_12x2":
        rng.shuffle(ids)
        return {s: i // 2 for i, s in enumerate(ids)}, 12
    if kind == "rand_8x1":
        pick = rng.sample(ids, 8)
        return {s: i for i, s in enumerate(pick)}, 8
    raise ValueError(kind)


def mono_in_8(sid: int, rng: random.Random):
    """our team 0 owns sid alone in its zones; 7 teams own 14 stores outside sid's zones."""
    zs = set(M.stores[sid].zone_ids)
    others = [s.id for s in M.stores if s.id != sid and not (set(s.zone_ids) & zs)]
    pick = rng.sample(others, min(14, len(others)))
    own = {sid: 0}
    for i, s in enumerate(pick):
        own[s] = 1 + i // 2
    return own, 8


def main(n_seeds=12):
    rng = random.Random(7)
    print("## 1. Monopoly store: alone in the game vs monopoly while 7 other teams operate elsewhere\n")
    print("| store | pop | doc01 op alone | doc05 op alone | doc01 op, 7 rivals elsewhere | doc05 op, 7 rivals elsewhere |")
    print("|---|---|---|---|---|---|")
    for name in ["Ginger Salt Shop", "Juniper Water Market", "Duneshade Trade Depot", "Malachite Salt Shop"]:
        sid = next(s.id for s in M.stores if s.name == name)
        pop = sum(M.zones[z].population for z in M.stores[sid].zone_ids)
        a1 = play_doc01({sid: 0}, 1)[0][0]
        a5 = play_doc05({sid: 0}, 1, 1)[0][0]
        b1, b5 = [], []
        for k in range(n_seeds):
            own, n = mono_in_8(sid, random.Random(100 + k))
            b1.append(play_doc01(own, n)[0][0])
            b5.append(play_doc05(own, n, 100 + k)[0][0])
        print(f"| {name} | {pop} | {a1:,} | {a5:,} | {statistics.mean(b1):,.0f} | {statistics.mean(b5):,.0f} |")

    print("\n## 2. Random allocations: realised gross profit per OWNED store (T=50)\n")
    print("| scenario | owned | operator | mean/store | median/store | by n_z (owned stores in the store's busiest zone): mean profit [count] | profit per unit eff-pop | pool (all teams) |")
    print("|---|---|---|---|---|---|---|---|")
    for kind in ["rand_8x1", "rand_8x2", "rand_12x2"]:
        for opname in ["doc01", "doc05"]:
            per_store, by_n, per_pop, pools = [], defaultdict(list), [], []
            for k in range(n_seeds):
                own, n = scenario_own(kind, random.Random(1000 + k))
                if opname == "doc01":
                    prof, eng = play_doc01(own, n)
                else:
                    prof, eng = play_doc05(own, n, 1000 + k)
                pools.append(sum(prof.values()))
                stores_of = defaultdict(list)
                for s, t in own.items():
                    stores_of[t].append(s)
                for t, ss in stores_of.items():
                    # attribute team profit to stores by effective population share
                    ep = {s: eff_pop(own, s) for s in ss}
                    for s in ss:
                        v = prof[t] * ep[s] / sum(ep.values())
                        per_store.append(v)
                        by_n[zone_count(own, s)].append(v)
                        per_pop.append(v / ep[s])
            byn = "; ".join(f"n={k}: {statistics.mean(v)/1000:.0f}k [{len(v)}]" for k, v in sorted(by_n.items()))
            print(f"| {kind} | {len(own)} | {opname} | {statistics.mean(per_store):,.0f} | {statistics.median(per_store):,.0f} | "
                  f"{byn} | {statistics.mean(per_pop):.0f} | {statistics.mean(pools):,.0f} |")


if __name__ == "__main__":
    main()
