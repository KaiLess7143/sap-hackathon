import json,sys,itertools
rd=sys.argv[1];K=4274;ICPT=-71362
res={};Z=None
for l in open(rd+'/events.jsonl'):
    e=json.loads(l)
    if e.get('event')=='auction' and e.get('parsed'):
        a=e['parsed']
        if a['status']!='OPEN' or a['storeName'] not in res: res[a['storeName']]=(a.get('currentLeader'),a.get('currentHighBid') or 0)
    if e.get('event')=='zone-stats': Z=e['parsed']
S={}
for z in Z['zones']:
    own=[s for s in z['stores'] if s['ownerTeam']]
    for s in z['stores']:
        d=S.setdefault(s['storeName'],dict(real=0,nom=0,zs=set()));d['real']+=z['population']/len(z['stores']);d['nom']+=z['population']/len(z['stores']);d['zs'].add(z['zoneId'])
for n,d in S.items(): d['buyer'],d['p']=res.get(n,(None,0))
mine=[n for n,d in S.items() if d['buyer']=='Echipa 13']
def pcf(d):
    return 0 if not d['buyer'] else max(1000,int(1.2*d['p']+2000)) if d['p']<60000 else int(d['p']*1.03)
def sc(pair,use_obs):
    r=sum(S[n]['real'] for n in pair);p=sum((S[n]['p'] if (use_obs and S[n]['buyer']=='Echipa 13') else pcf(S[n])) for n in pair)
    return 100000-p+ICPT+K*r, r, p
base=sc(mine,True);print('actual',[(n[8:],round(S[n]['real']),S[n]['p']) for n in mine],'model score',round(base[0]),'real',round(base[1]),'paid',base[2])
cands=[n for n,d in S.items() if d['buyer'] and d['buyer']!='Echipa 13' or n in mine]
out=[]
for a,b in itertools.combinations(cands,2):
    if S[a]['zs']&S[b]['zs']: continue
    s,r,p=sc((a,b),True)
    if p>97000: continue
    out.append((s,a,b,r,p))
out.sort(reverse=True)
for s,a,b,r,p in out[:6]: print(f"{a[8:]}+{b[8:]} real {r:.0f} paid {p} model {s-base[0]:+,.0f}")
def one(a,b):
    s,r,p=sc((a,b),True);print(f"  {a[8:]}+{b[8:]} real {r:.0f} paid {p} model {s-base[0]:+,.0f}")
print('named:');
for a,b in [x.split('+') for x in sys.argv[2:]]: one('Outpost '+a,'Outpost '+b)
