import json,sys,collections
rd=sys.argv[1]
m=None
for l in open(rd+'/http.jsonl'):
    try:d=json.loads(l)
    except: continue
    r=d.get('reply')
    if d.get('path')=='/game/state' and isinstance(r,dict): m=r
names={s['id']:s['name'] for s in m['stores']}
pop={z['id']:z['population'] for z in m['zones']}
W={};ZS=collections.defaultdict(list)
for z in m['zones']:
    for s in z['storeIds']: W[names[s]]=W.get(names[s],0)+z['population']/len(z['storeIds']); ZS[names[s]].append(z['id'])
res={};T={};Z=None;Zmid=None
for l in open(rd+'/events.jsonl'):
    e=json.loads(l)
    if e.get('event')=='auction' and e.get('parsed'):
        a=e['parsed']
        if a['status']!='OPEN' or a['storeName'] not in res: res[a['storeName']]=(a.get('currentLeader'),a.get('currentHighBid') or 0)
    if e.get('event')=='tick':
        p=json.loads(e['raw']);T[p['tick']]={x['teamName']:x for x in p['leaderboard']}
    if e.get('event')=='zone-stats':
        Z=e['parsed']
        if Zmid is None and len(T) and max(T)>=60: Zmid=Z
Zf=Z
tk=max(T);print('lasttick',tk)
def share(Zs):
    own={};rat={}
    for z in Zs['zones']:
        for s in z['stores']:
            if s['ownerTeam']: own[(z['zoneId'],s['storeName'])]=s['ownerTeam'];rat[(z['zoneId'],s['storeName'])]=s['rating']
    out=collections.defaultdict(lambda:[0,0,0]) # share_rating, share_equal, n_comp
    for z in Zs['zones']:
        os_=[s for s in z['stores'] if s['ownerTeam']]
        tr=sum(s['rating'] for s in os_)
        for s in os_:
            t=s['ownerTeam'];out[t][0]+=z['population']*s['rating']/tr;out[t][1]+=z['population']/len(os_)
            out[t][2]+=len(os_)
    return out
sh=share(Zf)
teams=T[tk].keys()
rows=[]
t1=T[1] if 1 in T else T[min(T)]
for t in teams:
    st=[(s,round(W[s]),res[s][1]) for s in res if res[s][0]==t]
    paid=sum(p for _,_,p in st);val=sum(v for _,v,_ in st)
    def rev(a,b):
        a=min(a,tk);b=min(b,tk)
        return (T[b][t]['totalRevenue']-T[a][t]['totalRevenue'])/max(1,b-a)
    r=sorted(T[tk],key=lambda x:-T[tk][x]['score']).index(t)+1
    rows.append(dict(team=t,stores=st,val=val,paid=paid,cash=t1[t]['balance'],r1=rev(1,50),r2=rev(50,200),r3=rev(200,500) if tk>200 else 0,score=T[tk][t]['score'],rank=r,rev=T[tk][t]['totalRevenue'],shr=sh[t][0],she=sh[t][1],ncomp=sh[t][2]))
json.dump(rows,open(rd.rstrip('/').split('/')[-1]+'.json','w'))
for x in sorted(rows,key=lambda x:x['rank']):
    print(f"{x['rank']:2d} {x['team'][:16]:16s} val{x['val']:4d} paid{x['paid']:6d} cash{x['cash']:6d} shr{x['shr']:6.0f} eq{x['she']:6.0f} r1 {x['r1']:6.1f} r2 {x['r2']:6.1f} r3 {x['r3']:6.1f} score{x['score']:7d} {[(a[10:],b,c) for a,b,c in x['stores']]}")
