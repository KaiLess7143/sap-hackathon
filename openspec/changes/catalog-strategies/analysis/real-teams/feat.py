import csv,glob,os,json,collections,sys
B='/private/tmp/claude-501/s/940386876628/scratchpad/auction_value/'
def rank(v):
    o=sorted(range(len(v)),key=lambda i:v[i]);r=[0]*len(v);i=0
    while i<len(o):
        j=i
        while j+1<len(o) and v[o[j+1]]==v[o[i]]: j+=1
        for k in range(i,j+1): r[o[k]]=(i+j)/2
        i=j+1
    return r
def sp(a,b):
    ra,rb=rank(a),rank(b);n=len(a);ma=sum(ra)/n;mb=sum(rb)/n
    c=sum((x-ma)*(y-mb) for x,y in zip(ra,rb));d=(sum((x-ma)**2 for x in ra)*sum((y-mb)**2 for y in rb))**.5
    return c/d if d else 0
def load(d):
    rd=lambda f:list(csv.DictReader(open(d+'db/'+f+'.csv')))
    pop={z['ID']:int(z['POPULATION']) for z in rd('zones')}
    zs=collections.defaultdict(list)
    for r in rd('zone_stores'): zs[r['ZONE_ID']].append(r['STORE_ID'])
    st={s['ID']:s for s in rd('stores')}
    rounds=sorted(rd('auction_rounds'),key=lambda r:int(r['ID']))
    pos={r['STORE_ID']:(i,int(r['WINNING_BID'] or 0),r['WINNER_TEAM_ID']) for i,r in enumerate(rounds)}
    tn={t['ID']:t['NAME'] for t in rd('teams')}
    # per store t50-200
    acc=collections.defaultdict(lambda:[0,0,0,0])
    for r in csv.DictReader(open(d+'stores_by_tick.csv')):
        t=int(r['tick'])
        if 50<=t<200 and r['sold']!='' and r['rating']!='' and r['revenue']!='':
            a=acc[r['store_id']];a[0]+=float(r['sold']);a[1]+=float(r['revenue']);a[2]+=float(r['rating']);a[3]+=1
    return pop,zs,st,pos,tn,acc
def features(pop,zs,st,pos):
    sz=collections.defaultdict(list)
    for z,ids in zs.items():
        for s in ids: sz[s].append(z)
    nom={s:sum(pop[z]/len(zs[z]) for z in sz[s]) for s in sz}
    # rank by nom
    order=sorted(nom,key=lambda s:-nom[s]);top5=set(order[:5]);top10=set(order[:10])
    F={}
    for s in sz:
        multi=lambda o:len(sz[o])>=2
        f={}
        f['nom']=nom[s];f['nz']=len(sz[s])
        f['maxz']=max(pop[z] for z in sz[s]);f['minz']=min(pop[z] for z in sz[s])
        # strong rivals: other multi-zone stores in its zones
        f['nm']=-sum(sum(1 for o in zs[z] if o!=s and multi(o)) for z in sz[s])
        f['expA']=sum(pop[z]/(1+sum(1 for o in zs[z] if o!=s and multi(o))) for z in sz[s])
        f['expB']=sum(pop[z]/(1+sum(1 for o in zs[z] if o!=s and (multi(o) or nom[o]>=nom_cut))) for z in sz[s]) if False else 0
        f['top5ov']=-sum(1 for z in sz[s] for o in zs[z] if o!=s and o in top5)
        f['top10ov']=-sum(1 for z in sz[s] for o in zs[z] if o!=s and o in top10)
        # rivals weighted by their nom (strong stores take share)
        f['rivnom']=-sum(nom[o] for z in sz[s] for o in zs[z] if o!=s)
        f['expC']=sum(pop[z]/(1+sum(nom[o]/300 for o in zs[z] if o!=s)) for z in sz[s]) # soft
        f['shelf']=int(st[s]['SHELF_CAPACITY']) if s in st else 0
        f['pos']=-pos[s][0] if s in pos else 0   # earlier auction = higher
        f['price']=pos[s][1] if s in pos else 0
        F[s]=f
    return F,sz
