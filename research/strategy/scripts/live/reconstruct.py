"""Reconstruct rivals' selling price per tick from PUBLIC data only:
zone-stats (ratings+owners per store), zone populations, supplier list (avg price -> reservation),
leaderboard totalRevenue deltas. Assumes default demand settings (k=3, 1.5 units/customer)
and that the rival served all willing demand (stock not binding)."""
import json, sys
K, DPC = 3.0, 1.5
recs = [json.loads(l) for l in open(sys.argv[1] if len(sys.argv) > 1 else 'logs/game_a.jsonl')]
sup = next(r for r in recs if r['kind'] == 'snapshot' and r['tick'] == 1)['snap']['suppliers']
R = K * sum(s['pricePerUnit'] for s in sup) / len(sup)
ticks, zone_after = {}, {}
last = 0
for r in recs:
    if r['kind'] == 'sse_tick':
        last = r['data']['tick']; ticks[last] = r['data']
    elif r['kind'] == 'sse_zone':
        zone_after[last] = r['data']

def jround(x):  # Java Math.round (half up)
    import math
    return int(math.floor(x + 0.5))

def store_units(sid, p, zs):
    units = 0
    for z in zs['zones']:
        owned = [s for s in z['stores'] if s['ownerTeam']]
        tot = sum(s['rating'] for s in owned)
        for s in owned:
            if s['storeId'] != sid: continue
            c = jround(z['population'] * s['rating'] / tot)
            pool = jround(c * DPC)
            units += jround(pool * max(0.0, 1 - p / R))
    return units

def solve(team, drev, zs):
    import itertools
    sids = sorted({s['storeId'] for z in zs['zones'] for s in z['stores'] if s['ownerTeam'] == team})
    prices = range(1, int(R) + 2)  # last value = at/above reservation (sells nothing)
    sols = []
    for combo in itertools.product(prices, repeat=len(sids)):
        if sum(p * store_units(sid, p, zs) for sid, p in zip(sids, combo)) == drev:
            sols.append(combo)
    return sols

out = []
for team, truth in [('Team Beta', (40,)), ('Team Epsilon', (30, 66)), ('Team Alpha', (60, 66))]:
    for t in sorted(ticks):
        if t < 3 or ticks[t]['phase'] not in ('PLAYING', 'FINISHED') or (t - 1) not in zone_after: continue
        rev = {e['teamName']: e['totalRevenue'] for e in ticks[t]['leaderboard']}
        prev = {e['teamName']: e['totalRevenue'] for e in ticks[t - 1]['leaderboard']}
        d = rev[team] - prev[team]
        cands = solve(team, d, zone_after[t - 1])
        out.append((team, t, d, cands, truth))
ok = sum(1 for o in out if len(o[3]) == 1 and all(a == b or (b >= R and a >= R) for a, b in zip(o[3][0], o[4])))
nz = sum(1 for o in out if any(all(a == b or (b >= R and a >= R) for a, b in zip(c, o[4])) for c in o[3]))
print('truth among candidates:', nz, '/', len(out))
for o in out[::7]:
    print(o[0], o[1], o[2], o[3][:6], len(o[3]), o[4])
print(f'exact unique recoveries: {ok}/{len(out)}  (R={R:.4f})')

# Prices are persistent settings: intersect candidate sets over a sliding window of 3 ticks.
from collections import defaultdict
by_team = defaultdict(list)
for o in out:
    by_team[o[0]].append(o)
for team, rows in by_team.items():
    uniq = 0
    for i in range(2, len(rows)):
        inter = set(rows[i][3]) & set(rows[i-1][3]) & set(rows[i-2][3])
        uniq += (len(inter) == 1)
    print(team, 'unique after 3-tick intersection:', uniq, '/', len(rows) - 2)
