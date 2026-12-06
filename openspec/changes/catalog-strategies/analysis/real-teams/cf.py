import json,sys,collections,itertools
rd=sys.argv[1];K=float(sys.argv[2]) if len(sys.argv)>2 else 4274
res={};Z=None;tk=0
for l in open(rd+'/events.jsonl'):
    e=json.loads(l)
    if e.get('event')=='auction' and e.get('parsed'):
        a=e['parsed']
        if a['status']!='OPEN' or a['storeName'] not in res: res[a['storeName']]=(a.get('currentLeader'),a.get('currentHighBid') or 0)
    if e.get('event')=='zone-stats': Z=e['parsed']
S={}  # store -> dict
for z in Z['zones']:
    own=[s for s in z['stores'] if s['ownerTeam']]
    for s in z['stores']:
        d=S.setdefault(s['storeName'],dict(nom=0,real=0,z=0,rating=s['rating'],owner=s['ownerTeam']))
        d['nom']+=z['population']/len(z['stores']);d['z']+=1
        d['real']+=z['population']/max(1,len(own)) 
        d.setdefault('oc',[]).append(len(own))
out=[]
for n,d in S.items():
    o,p=res.get(n,(None,0));out.append((n,round(d['nom']),round(d['real']),d['z'],d['oc'],o,p))
out.sort(key=lambda x:-x[2])
print('store nom real zones owned/zone buyer price  U=K*real-price')
for n,nom,real,z,oc,o,p in out[:22]:
    print(n[8:],nom,real,z,oc,(o or '-')[:12],p,round((K*real-p)/1000))
json.dump({n:dict(real=r,price=p,buyer=o) for n,nom,r,z,oc,o,p in out},open(rd.rstrip('/').split('/')[-1]+'.stores.json','w'))
