"""Synthetic independent oracle for merge.predict and merge.draw, no study input.
Run with python -B check_merge.py (no -O). Requires scipy, numpy.
"""
from pathlib import Path
from fractions import Fraction as F
import numpy as np,hashlib,json,time,sys
from itertools import combinations_with_replacement,product
from collections import Counter
from scipy.optimize import linprog
import scipy,merge
assert __debug__
E=F(1,10);seed=130061
rng=np.random.default_rng(seed)
N=Counter();worst=Counter()
def check(k,x,y,tol=3e-12):
    err=np.max(np.abs(np.asarray(x,dtype=float)-np.asarray(y,dtype=float)))
    worst[k]=max(worst[k],float(err))
    assert err<=tol,(k,x,y)
def evaluate(order):
    r=np.argsort(order)+1
    return np.column_stack((1./r,r<=1,r<=3,r<=10))
def one(s,v,w,lp=False):
    n=len(v);N['lists']+=1
    assert len(s)==n
    orig=(np.array(s),np.array(v))
    s=np.array(s);v=np.array(v,dtype=bool)
    sco,diag=merge.predict(s,v,w)
    assert set(sco)=={'base','full','det','brm','globalmix'}
    b=sorted(range(n),key=lambda j:-F(float(s[j])))
    f=sorted(range(n),key=lambda j:-(F(float(s[j]))+F(float(w))*int(v[j])))
    assert np.array_equal(s,orig[0]) and np.array_equal(v,orig[1])
    B=evaluate(b);F1=evaluate(f)
    check('base',sco['base'],B)
    check('full',sco['full'],F1)
    M=[j for j in b if v[j]]
    U=[j for j in b if not v[j]]
    rb=np.argsort(b)+1;rf=np.argsort(f)+1
    a=tuple(rb[j]-i for i,j in enumerate(U,1))
    c=tuple(rf[j]-i for i,j in enumerate(U,1))
    m=len(M)
    # Rebuild each row by an explicit rational crossing-cost sweep.
    fixed=[];t=[]
    for i,(lo,hi) in enumerate(zip(a,c),1):
        left=E;g=lo;pr=F(0)
        for j in range(lo+1,hi+1):
            cost=F(1,int(i+j-1))-F(1,int(i+j))
            if cost>left:
                pr=left/cost;break
            g+=1;left-=cost
        fixed.append(g);t.append(pr)
    def combine(x):
        res=[];p=0
        for dest,u in zip(x,U):
            res+=M[p:dest];p=dest
            res.append(u)
        return res+M[p:]
    det=combine(fixed)
    check('det',sco['det'],evaluate(det))
    thresholds=sorted(set(t+[F(0),F(1)]))
    expected=np.zeros((n,4))
    top=0.;maxloss=0.
    for l,h in zip(thresholds,thresholds[1:]):
        N['support_orders']+=1
        x=[k+int(q>l) for k,q in zip(fixed,t)]
        assert x==sorted(x)
        exact=combine(x)
        for z in [float(l),float((l+h)/2),np.nextafter(float(h),0.)]:
            check('draw',merge.draw(s,v,w,z),exact)
        loss=B[:,0]-evaluate(exact)[:,0]
        maxloss=max(maxloss,max(loss))
        if exact[0]!=b[0]:top+=float(h-l)
        expected+=float(h-l)*evaluate(exact)
    check('brm_expected',sco['brm'],expected)
    full_loss=[F(1,int(k))-F(1,int(j)) for k,j in zip(rb,rf)]
    fullmax=max(full_loss)
    pg=float(E/fullmax) if fullmax>E else 1.
    mix=pg*F1+(1-pg)*B
    check('mix_expected',sco['globalmix'],mix)
    expdiag=dict(max_full_loss=float(fullmax),max_brm_loss=max(B[:,0]-expected[:,0]),
            max_det_loss=max(B[:,0]-evaluate(det)[:,0]),max_global_loss=max(B[:,0]-mix[:,0]),
            n_bound=sum(x>E for x in full_loss),n_fractional=sum(x>0 for x in t),
            p_global=pg,p_top=top,mean_full_loss=sum(max(x,0) for x in full_loss)/n,
            max_draw_loss=maxloss)
    assert set(diag)==set(expdiag)
    for k,r in expdiag.items():
        assert type(diag[k]) is float
        check('diag',r,diag[k])
    for k in ['brm','det','globalmix']:
        assert max(B[:,0]-sco[k][:,0])<=.1+1e-14
    if lp:
        L=[combine(x) for x in combinations_with_replacement(range(m+1),len(U))
            if all(z<=j<=y for z,j,y in zip(a,x,c))]
        mat=np.stack([evaluate(ordr)[:,0] for ordr in L])
        pi=np.sort(rng.random(n))[::-1][rf-1]
        pi/=sum(pi)
        obj=mat@pi
        res=linprog(-obj,A_ub=-mat.T,b_ub=.1-B[:,0],
               A_eq=np.ones((1,len(L))),b_eq=[1],bounds=(0,None),method='highs',
               options={'primal_feasibility_tolerance':1e-10,'dual_feasibility_tolerance':1e-10})
        assert res.success
        check('random_LP',-res.fun,sco['brm'][:,0]@pi,2e-9)
        feasible=np.all(B[:,0]-mat<=.1+1e-13,axis=1)
        check('det_enumeration',max(obj[feasible]),sco['det'][:,0]@pi)
        N['LP']+=1
        N['LP_orders']+=len(L)
for n in range(1,5):
    for s in product([-1,0,1],repeat=n):
        for v in product([False,True],repeat=n):
            one(s,v,1)
            N['small_integral_tie_key_lists']+=1
for n in range(1,10):
    for _ in range(36):
        s=rng.integers(-3,4,n)/2
        one(s,rng.integers(0,2,n),rng.choice([0.,.5,1.,4.,1e-20]),True)
for n in (10,12,32,100,128):
    one(np.arange(n)[::-1],np.arange(n)>=9,n+2)
    for _ in range(25):one(rng.normal(size=n),rng.integers(0,2,n),rng.random()*6)
for case in [
    ([0.,1.,2.],[0,1,1],1e24),
    ([1.,0.,0.],[0,1,0],1.),
    ([1.,1.,1.],[0,1,0],1e-20),
    ([1.,np.nextafter(1.,0.),1.],[0,1,0],2**-54),
    ([0.,1e-40,1.],[1,1,0],1.),
    ([2.,1.,1.],[0,0,0],20.),
    ([2.,1.,1.],[1,1,1],20.),
    ([2.,1.,1.],[0,1,1],0.),
]:
    one(*case,lp=True)
    N['explicit_edge_cases']+=1
cases=[(rng.standard_normal(20000),rng.random(20000)<.15,1.5) for j in range(5)]
for c in cases:merge.predict(*c)
reps=100
t0=time.monotonic()
for i in range(reps):merge.predict(*cases[i%5])
seconds=time.monotonic()-t0
def digest(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
print(json.dumps(dict(status='PASS',scope='synthetic only, exact binary64 inputs and common stable key',
    seed=seed,counts=N,maximum_absolute_discrepancy=worst,
    benchmark=dict(n=20000,calls=reps,seconds=seconds,seconds_per_query=seconds/reps),
    hashes={'merge.py':digest(merge.__file__),'check_merge.py':digest(__file__)},
    versions=dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__)),indent=2))
