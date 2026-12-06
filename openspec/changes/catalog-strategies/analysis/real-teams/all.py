import json,csv,glob,os,collections,sys
sys.path.insert(0,'.')
RR="/Users/vic/Documents/hackathon sap/sap-hackathon/runs/live/"
B='/private/tmp/claude-501/s/940386876628/scratchpad/auction_value/'
games={}
def live(g):
    m=None
    for b in ['winner','climber','apex']:
        p=RR+f'{g}-{b}/'
        if not os.path.exists(p+'http.jsonl'): continue
        for l in open(p+'http.jsonl'):
            try:d=json.loads(l)
            except: continue
            if d.get('path')=='/game/state' and isinstance(d.get('reply'),dict) and d['reply'].get('zones'): m=d['reply']
        if m: break
    if not m: return None
    nm={s['id']:s['name'] for s in m['stores']}
    nom={};nz={}
    for z in m['zones']:
        for s in z['storeIds']: nom[nm[s]]=nom.get(nm[s],0)+z['population']/len(z['storeIds']);nz[nm[s]]=nz.get(nm[s],0)+1
    rounds={};T={}
    for b in ['winner','climber','apex']:
        p=RR+f'{g}-{b}/events.jsonl'
        if not os.path.exists(p): continue
        for l in open(p):
            e=json.loads(l)
            if e.get('event')=='auction' and e.get('parsed'):
                a=e['parsed'];i=a['roundId']
                if i not in rounds or a['status']!='OPEN': rounds[i]=a
            if e.get('event')=='tick':
                q=json.loads(e['raw']);T[q['tick']]={x['teamName']:x for x in q['leaderboard']}
    if not T or max(T)<400: return None
    ids=sorted(rounds);rows=[]
    sales=[(rounds[i]['currentLeader'],rounds[i]['storeName'],rounds[i]['currentHighBid'],ids.index(i)/len(ids)) for i in ids if rounds[i]['status']!='OPEN' and rounds[i].get('currentLeader')]
    return dict(nom=nom,nz=nz,sales=sales,T=T)
def tar(d):
    rd=lambda f:list(csv.DictReader(open(d+'db/'+f+'.csv')))
    pop={z['ID']:int(z['POPULATION']) for z in rd('zones')};zs=collections.defaultdict(list)
    for r in rd('zone_stores'): zs[r['ZONE_ID']].append(r['STORE_ID'])
    nom={};nz={}
    for z,ids in zs.items():
        for s in ids: nom[s]=nom.get(s,0)+pop[z]/len(ids);nz[s]=nz.get(s,0)+1
    tn={t['ID']:t['NAME'] for t in rd('teams')}
    R=sorted(rd('auction_rounds'),key=lambda r:int(r['ID']))
    sales=[(tn[r['WINNER_TEAM_ID']],r['STORE_ID'],int(r['WINNING_BID']),i/len(R)) for i,r in enumerate(R) if r['WINNER_TEAM_ID']]
    T=collections.defaultdict(dict)
    for r in csv.DictReader(open(d+'teams_by_tick.csv')):
        T[int(r['tick'])][r['team']]=dict(score=int(r['score']),balance=int(r['balance']),totalRevenue=int(r['total_revenue']))
    # bids: last bid time, number of bids by winner
    bids=collections.defaultdict(list)
    for r in rd('auction_bids'): bids[r['ROUND_ID']].append((r['TIMESTAMP'],r['TEAM_ID'],int(r['AMOUNT'])))
    return dict(nom=nom,nz=nz,sales=sales,T=dict(T))
for g in ['20261205T234911Z','20261206T003605Z','20261206T010035Z','20261206T013818Z','20261206T020327Z','20261206T031901Z']:
    x=live(g)
    if x: games[g]=x
for d in sorted(glob.glob(B+'tar_*/*/')): games[os.path.basename(d.rstrip('/'))[16:22]]=tar(d)
rows=[]
for g,x in games.items():
    T=x['T'];tk=max(T);t1=T.get(1) or T[min(k for k in T if k>0)]
    top=sorted(x['nom'].values(),reverse=True);spread=1-top[9]/top[0]
    teams=[t for t in T[tk] if T[tk][t]['score']!=100000 or any(s[0]==t for s in x['sales'])]
    order=sorted(teams,key=lambda t:-T[tk][t]['score'])
    for t in teams:
        st=[(x['nom'][s],x['nz'][s],p,r) for (b,s,p,r) in x['sales'] if b==t]
        if not st: continue
        def rv(a,b):
            return (T[b][t]['totalRevenue']-T[a][t]['totalRevenue'])/(b-a) if a in T and b in T and t in T[a] else 0
        rows.append(dict(g=g,spread=spread,top=top[0],team=t,rank=order.index(t)+1,n=len(order),score=T[tk][t]['score'],spent=sum(s[2] for s in st),cash=t1[t]['balance'] if t in t1 else -1,st=st,r2=rv(50,200),nomsum=sum(s[0] for s in st)))
json.dump(rows,open('allrows.json','w'))
for g,x in games.items():
    top=sorted(x['nom'].values(),reverse=True);print(g,len(x['sales']),round(top[0]),round(top[9]),round(1-top[9]/top[0],2),max(x['T']))
print(len(rows))
