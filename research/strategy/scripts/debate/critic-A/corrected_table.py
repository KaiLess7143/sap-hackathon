"""Corrected per-store value table (T=50, default map).

V(store) = kappa * sum_z P_z * E[1/n_z]
kappa = realised profit per unit of effective population over 50 ticks:
  515 = doc 01 operator ALONE in the game (idealised: all supply at 18)
  437 = doc 01 operator, 8-12 teams operating (supplier contention) [value_decomp.py]
  370 = doc 05 operator in the same setting                          [value_decomp.py]
E[1/n_z] from doc 01's hypergeometric expected_share (random owners).
Run: PYTHONPATH=.../sim-ref python corrected_table.py
"""
import sys
sys.path.insert(0, "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/auction")
from common import GAME_MAP  # noqa: E402
from store_values import expected_share  # noqa: E402

K_GOOD, K_DOC05 = 437, 370
print("| store | zones | pop | mono (certain), kappa=437 | full zone (all stores owned) | E[V] N=8 random owners | E[V] N=12+ (all sold) | doc 01 'Monopol T50' |")
print("|---|---|---|---|---|---|---|---|")
rows = []
for s in GAME_MAP.stores:
    pop = sum(GAME_MAP.zones[z].population for z in s.zone_ids)
    full = sum(GAME_MAP.zones[z].population / len(GAME_MAP.zones[z].store_ids) for z in s.zone_ids)
    e8 = expected_share(s.id, 16) * pop
    rows.append((pop * K_GOOD, s, pop, full, e8))
seen = set()
for mono, s, pop, full, e8 in sorted(rows, key=lambda r: -r[0]):
    key = (tuple(GAME_MAP.zones[z].name for z in s.zone_ids))
    zn = "+".join(f"{GAME_MAP.zones[z].name.split()[0]}({GAME_MAP.zones[z].population}/{len(GAME_MAP.zones[z].store_ids)})" for z in s.zone_ids)
    print(f"| {s.name} | {zn} | {pop} | {mono/1000:.0f}k | {full*K_GOOD/1000:.0f}k | {e8*K_GOOD/1000:.0f}k | {full*K_GOOD/1000:.0f}k | {pop*515/1000:.0f}k |")
