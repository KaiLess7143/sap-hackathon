import json
def solve(A,b):
    n=len(b);M=[r[:]+[b[i]] for i,r in enumerate(A)]
    for i in range(n):
        p=max(range(i,n),key=lambda r:abs(M[r][i]));M[i],M[p]=M[p],M[i]
        for r in range(n):
            if r!=i:
                f=M[r][i]/M[i][i];M[r]=[a-f*c for a,c in zip(M[r],M[i])]
    return [M[i][n]/M[i][i] for i in range(n)]
def fit(R,y,cols):
    X=[[1]+[x[c] for c in cols] for x in R];Y=[x[y] for x in R];k=len(X[0])
    A=[[sum(r[i]*r[j] for r in X) for j in range(k)] for i in range(k)];b=[sum(r[i]*yy for r,yy in zip(X,Y)) for i in range(k)]
    c=solve(A,b);m=sum(Y)/len(Y);p=[sum(ci*xi for ci,xi in zip(c,r)) for r in X]
    r2=1-sum((a-q)**2 for a,q in zip(Y,p))/sum((a-m)**2 for a in Y)
    print(y,cols,[round(v,2) for v in c],'R2',round(r2,2),'n',len(R));return c
