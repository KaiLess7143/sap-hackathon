import sys;sys.path.insert(0,'.')
import glob
from feat import *
from ols import fit,solve
rows=json.load(open('rows_tar.json'))
# add expR(ps) needs zone structures: recompute
G={}
for d in sorted(glob.glob(B+'tar_*/*/')):
    g=os.path.basename(d.rstrip('/'))[16:22];pop,zs,st,pos,tn,acc=load(d);G[g]=(pop,zs,st)
def expR(g,s,ps,pm=1.0):
    pop,zs,st=G[g];tot=0
    for z,ids in zs.items():
        if s in ids:
            oth=sum((pm if sum(1 for zz in zs.values() if o in zz)>=2 else ps) for o in ids if o!=s)
            tot+=pop[z]/(1+oth)
    return tot
for ps in [0,0.3,0.6,0.8,0.9,1.0]:
    for r in rows: r['e%d'%(ps*10)]=expR(r['g'],r['id'],ps)
def wg(a,b,R=None):
    out=[]
    for g in sorted(set(r['g'] for r in rows)):
        R=[r for r in rows if r['g']==g];out.append(sp([r[a] for r in R],[r[b] for r in R]))
    return out
for n in ['nom','e0','e3','e6','e8','e9','e10','real']:
    w=wg(n,'cust');print(n,[round(x,2) for x in w],round(sum(w)/4,3))
json.dump(rows,open('rows_tar2.json','w'))
