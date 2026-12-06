import sys;sys.path.insert(0,'.')
import glob
from feat import *
rows=[]
for d in sorted(glob.glob(B+'tar_*/*/')):
    g=os.path.basename(d.rstrip('/'))[16:22]
    pop,zs,st,pos,tn,acc=load(d);F,sz=features(pop,zs,st,pos)
    own=sum(1 for s in st if st[s]['OWNER_ID'])
    # owned count per zone (realised competition)
    for s,a in acc.items():
        if a[3]<100 or not st[s]['OWNER_ID']: continue
        f=dict(F[s]);f['g']=g;f['id']=s
        f['cust']=a[0]/a[3];f['rev']=a[1]/a[3];f['rating']=a[2]/a[3]
        f['real']=sum(pop[z]/sum(1 for o in zs[z] if st[o]['OWNER_ID']) for z in sz[s])
        f['realr']=0
        rows.append(f)
json.dump(rows,open('rows_tar.json','w'))
names=['nom','nz','maxz','minz','nm','expA','top5ov','top10ov','rivnom','expC','shelf','pos','price','rating','real']
print(len(rows))
# within-game spearman, averaged
def wg(a,b):
    out=[]
    for g in set(r['g'] for r in rows):
        R=[r for r in rows if r['g']==g];out.append(sp([r[a] for r in R],[r[b] for r in R]))
    return sum(out)/len(out)
print('feature  vs cust  vs rev (mean within-game spearman)')
for n in names: print(f"{n:8s} {wg(n,'cust'):5.2f} {wg(n,'rev'):5.2f}")
