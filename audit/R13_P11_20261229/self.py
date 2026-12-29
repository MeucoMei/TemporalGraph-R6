from events import *
from itertools import permutations,groupby
from collections import Counter
def checks():
    start=now()
    rng=np.random.default_rng(1101);r=Past(61);records=[];pairs=match=0
    for t in range(86400,31*86400,8*3600):
        rows=[(u,v,t,0) for u,v in rng.integers(1,61,(20,2)).tolist() if u!=v]
        for u,v,_,_ in rows[:4]:
            if not r.sent[u] or not r.received[v] or v in r.nbr[u]:continue
            def get(a):
                s=[t-z for i,j,z,_ in records if i==a];b=[t-z for i,j,z,_ in records if j==a]
                A={j for i,j,z,_ in records if i==a};B={i for i,j,z,_ in records if j==a}
                n={k:min(t-z for i,j,z,_ in records if {i,j}=={a,k}) for k in A|B}
                p=[len(s),len(b),len(A),len(B),len(n),max(s+b),min(s+b),min(s,default=0),min(b,default=0)]
                p += [sum(i<x<=j for x in d) for i,j in [(0,W),(W,2*W),(0,day)] for d in [s,b]]
                assert tuple(p)==r.endpoints(a,t)
                return A,B,n
            A,B,n=get(u);C,D,o=get(v)
            common=n.keys() & o.keys()
            a=r.pair(u,v,t,r.endpoints(u,t),r.endpoints(v,t))
            assert a[30:35]==tuple(map(len,[common,A&C,A&D,B&C,B&D]))
            for j in range(2):
                L={z for z in common if W*j<n[z]<=W*(j+1)}
                H={z for z in common if W*j<o[z]<=W*(j+1)}
                assert a[41+j*2:43+j*2]==(len(L),len(H)) and a[50+j]==len(L&H)
            joint=lambda k:{(i,z) for i,j,z,_ in records if j==k}
            assert a[49]==len(joint(u)&joint(v))
            q=np.array(sorted(z for z in range(1,61) if r.received[z] and z not in [u,v] and z not in n),dtype=int)
            if a[30]>=2:
                target=np.array(profile(a));pool=[]
                for y in q.tolist():
                    b=r.pair(u,y,t,r.endpoints(u,t),r.endpoints(y,t))
                    p=np.array(profile(b))
                    if a[30]==b[30] and np.array_equal(np.floor(target[:5]),np.floor(p[:5])):pool.append((np.sum((p-target)**2),y))
                result=r.match(u,t,a,q,r.endpoints(u,t))
                assert (not pool and result is None) or (pool and min(pool)[1]==result[0])
                match+=1
            pairs+=1
        r.update(t,rows);records.extend(rows)
    times=0
    for d in range(1,24):
        for t in [3600*(2**d-1)+x for x in (-1,0,1)]:
            lo,hi=r.idle_bounds(t)
            assert lo<=t<=hi and int(math.log2(1+lo/3600))==int(math.log2(1+hi/3600))
            times+=1
    n=0
    for k in range(1,7):
        for a in range(k+1):
            for b in range(k+1):
                counts=[sum(x<b for x in p[:a]) for p in permutations(range(k))]
                assert abs(np.mean(counts)-a*b/k)<1e-12
                n+=1
    assert pairs>50 and match>20
    return dict(start=start,end=now(),pairs=pairs,pairing_brute_force=match,hour_bounds=times,permutation_checks=n,status='PASS',source=hashes(['events.py','self.py']))
if __name__=='__main__':
    r=checks();print(r);save(R/'self.json',r)
