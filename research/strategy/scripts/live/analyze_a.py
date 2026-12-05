import json, sys
recs=[json.loads(l) for l in open(sys.argv[1] if len(sys.argv)>1 else 'logs/game_a.jsonl')]
snaps={r['tick']:r['snap'] for r in recs if r['kind']=='snapshot'}
zones={}
ticks={}
for r in recs:
    if r['kind']=='sse_tick': ticks[r['data']['tick']]=r['data']
    if r['kind']=='sse_zone':
        # attach to latest tick seen
        zones[max(ticks) if ticks else 0]=r['data']
def inv(s):
    if not s or 'inventory' not in s: return None
    return sum(i['quantity'] for i in s['inventory'])
def rating(t,sid):
    z=zones.get(t)
    if not z: return None
    for zz in z['zones']:
        for s in zz['stores']:
            if s['storeId']==sid: return s['rating']
print('tick | inv10 inv7 inv1 inv4 inv13 inv5 inv23 | r7 r10 r1 r4 r13 r5 r23 r8(zeta)')
prev={}
for t in sorted(snaps):
    s=snaps[t]
    row=[inv(s.get(k)) for k in ['alpha:10','alpha:7','beta:1','gamma:4','delta:13','epsilon:5','epsilon:23','zeta:8']]
    rs=[rating(t,i) for i in [7,10,1,4,13,5,23,8]]
    print(t,'|',row,'|',' '.join('%.5f'%x if x is not None else '-' for x in rs))
print()
print('leaderboard per tick (score,balance,revenue)')
for t in sorted(ticks):
    lb={e['teamName']:(e['score'],e['balance'],e['totalRevenue']) for e in ticks[t]['leaderboard']}
    print(t, ticks[t]['phase'], {k.split()[-1]:v for k,v in lb.items() if k.split()[-1] in ('Alpha','Beta','Delta','Epsilon','Zeta')})
