"""Independent exact enumeration vs SciPy LP. Completely synthetic.
No study imports, no training, no data. Python >=3.10, numpy, scipy.
Run without -O. All system outputs are total orders. Equal scores must be
resolved upstream by the same label-free key before and after a uniform bonus.
"""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from itertools import combinations_with_replacement
from hashlib import sha256
import json, platform, sys, time
import numpy as np
import scipy
from scipy.optimize import linprog

assert __debug__
MAX_N = 6
PRIMARY = F(1,10)
EPS = (F(0), F(1,100), F(1,20), PRIMARY, F(1,6), F(1,2), F(1))
TOL = 2e-9
def H(r): return F(1,r)
def cost(i,j): return H(i+j-1)-H(i+j)
def ranks(x,m):
    # Candidate order in the returned tuple is U_1 ... U_u, M_1 ... M_m.
    u=len(x)
    return (tuple(i+t for i,t in enumerate(x,1)) +
            tuple(j+sum(t<j for t in x) for j in range(1,m+1)))
def drr(r): return tuple(map(H,r))
def closed(a,c,m,eps):
    floors=[]
    t=[]
    for i,(b,h) in enumerate(zip(a,c),1):
        g=max(k for k in range(b,h+1) if H(i+b)-H(i+k)<=eps)
        residual=eps-H(i+b)+H(i+g)
        floors.append(g)
        t.append(F(0) if g==h else residual/cost(i,g+1))
    assert all(0<=v<1 for v in t)
    assert all((floors[i],t[i])<=(floors[i+1],t[i+1]) for i in range(len(a)-1))
    cuts=sorted(set(t+[F(0),F(1)]))
    dist=Counter()
    for l,r in zip(cuts,cuts[1:]):
        x=tuple(g+int((l+r)/2<v) for g,v in zip(floors,t))
        assert all(k<=s<=h for k,s,h in zip(a,x,c)) and x==tuple(sorted(x))
        dist[x]+=r-l
    assert sum(dist.values())==1
    return tuple(floors),t,dist
def calc(deltas,x,m):
    y=[]
    for rr in ranks(x,m):
        y.append(H(rr))
    for i,v in enumerate(deltas,1):
        if not v:continue
        j=x[i-1]+1
        y[i-1]-=v*cost(i,j)
        y[len(x)+j-1]+=v*cost(i,j)
    return tuple(y)
def hit(deltas,x,m,k):
    y=[F(int(r<=k)) for r in ranks(x,m)]
    for i,v in enumerate(deltas,1):
        if not v:continue
        j=x[i-1]+1
        if i+j==k+1:
            y[i-1]-=v
            y[len(x)+j-1]+=v
    return tuple(y)
def check():
    timer=time.monotonic()
    ns=Counter();cases=Counter()
    worstgap=0.;worst_violation=0.;max_loss=F(0)
    for n in range(1,MAX_N+1):
        for m in range(n+1):
            u=n-m
            binary=list(combinations_with_replacement(range(m+1),u))
            R={x:ranks(x,m) for x in binary}
            D={x:drr(R[x]) for x in binary}
            assert all(sorted(z)==list(range(1,n+1)) for z in R.values())
            for a in binary:
                usable=[x for x in binary if all(k<=g for k,g in zip(a,x))]
                for c in usable:
                    valid=[x for x in usable if all(g<=h for g,h in zip(x,c))]
                    ns[n]+=1;cases['endpoints']+=1
                    cases['enumerated_intermediate_orders']+=len(valid)
                    A=np.asarray([D[x] for x in valid],dtype=float)
                    base=np.asarray(D[a],dtype=float)
                    pro=np.exp(-4*np.asarray(R[c])/n);pro/=sum(pro)
                    flat=1.+(np.asarray(R[c])<=max(1,n//2))
                    flat/=sum(flat)
                    for eps in EPS:
                        f,t,dist=closed(a,c,m,eps)
                        direct=calc(t,f,m)
                        assert set(dist)<=set(valid)
                        assert tuple(sum(dist[x]*D[x][k] for x in dist)
                                     for k in range(n))==direct
                        assert sum(direct)==sum(D[a])
                        assert all(x-y<=eps for x,y in zip(D[a],direct))
                        if eps==0:assert dist=={a:F(1)}
                        if eps==1:assert dist=={c:F(1)}
                        if eps==PRIMARY:
                            max_loss=max(max_loss,max(x-y for x,y in zip(D[a],direct)))
                            cases['primary']+=1
                            cases['primary_randomized']+=int(len(dist)>1)
                            cases['primary_top_can_change']+=int(any(R[x].index(1)!=R[a].index(1) for x in dist))
                            cases['primary_full_order_safe']+=int(dist=={c:F(1)})
                        for k in sorted(set([1,min(3,n),n])):
                            expected=tuple(sum(dist[x]*int(R[x][j]<=k) for x in dist)
                                           for j in range(n))
                            assert expected==hit(t,f,m,k)
                        ok=np.all(A>=base-float(eps)-1e-13,axis=1)
                        for pi in ([pro,flat] if eps==PRIMARY else [pro]):
                            # Pure and randomized checks both use true enumeration.
                            # LP has one column for each allowed complete ordering.
                            # All n budget constraints are included independently.
                            util=A@pi
                            res=linprog(-util,A_ub=-A.T,b_ub=float(eps)-base,
                                    A_eq=np.ones((1,len(valid))),b_eq=[1],bounds=(0,None),
                                    method='highs',options={'primal_feasibility_tolerance':1e-10,
                                              'dual_feasibility_tolerance':1e-10})
                            assert res.success,res.message
                            gap=abs(float(res.fun+np.dot(np.asarray(direct,dtype=float),pi)))
                            vio=max(float(np.max(base-res.x@A))-float(eps),0.)
                            assert gap<=TOL and vio<=TOL
                            assert abs(util[valid.index(f)]-max(util[ok]))<=TOL
                            worstgap=max(worstgap,gap);worst_violation=max(worst_violation,vio)
                            cases['lp_solves']+=1
                            cases['deterministic_comparisons']+=1
                            if eps==PRIMARY and pi is pro:
                                cases['primary_strict_random_advantage']+=int(
                                    -res.fun>max(util[ok])+TOL)
    return {'scope':'synthetic only, all binary endpoint pairs a<=c, n=1..6, all intermediate ordered merges',
      'script_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
      'primary_epsilon':str(PRIMARY),'epsilon_grid':[str(e) for e in EPS],
      'endpoint_pairs_by_total_list_size':dict(ns),'counts':dict(cases),
      'posterior':'strict exp(-4*r_full/n), plus two-level nonincreasing posterior at epsilon=1/10',
      'max_exact_primary_expected_recipient_RR_loss':str(max_loss),
      'exact_arithmetic_checks':'joint support, feasibility, exact RR, Hits, mass, rank conservation',
      'solver':'scipy.optimize.linprog(method=highs)','solver_gap_tolerance':TOL,
      'max_absolute_LP_utility_discrepancy':worstgap,
      'max_LP_RR_budget_violation':worst_violation,
      'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,
      'wall_seconds':round(time.monotonic()-timer,6),'result':'PASS'}
if __name__=='__main__':print(json.dumps(check(),indent=2))
