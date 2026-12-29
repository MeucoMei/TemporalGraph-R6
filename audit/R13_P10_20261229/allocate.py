"""Query-specific inverse risk on the union of active slots. No target input."""
from functools import lru_cache
import numpy as np
from scipy.optimize import linprog,linear_sum_assignment
from bidir import decompose
K=10
TOL=1.e-7
def price(d,idx,r):
    # idx indexes active U in proxy order. Only called with an all-U reference head.
    a=len(idx);D=np.r_[0.,d.cumsum()]
    h=int(np.floor(r));p=r-h
    j=np.arange(a+1)
    def F(t):
        return np.where(j<=K-t,D[j],D[K-t]+D[j+t]-D[K])
    f=F(h)
    if p:f=(1.-p)*f+p*F(h+1)
    b=d[idx]; floors=np.maximum(0.,b-.1)
    A=np.array([(f[k:]-np.r_[0.,np.sort(floors[k:])[::-1].cumsum()]).min() for k in range(a+1)])
    if A[0]<-1.e-12:raise ArithmeticError("incompatible individual floors")
    tau=max(0.,float(np.max((b.cumsum()-A[1:])/j[1:])))
    # No tolerance in setting quotas. Use exact membership, not subtraction of close sums.
    block=any(k>=K and idx[:k].max()<k for k in range(K,a+1))
    return tau,block

@lru_cache(maxsize=30)
def eq(n):
    x=np.arange(n*n);E=np.zeros((2*n,n*n))
    E[x//n,x]=1.;E[n+x%n,x]=1.
    return E

def problem(order,score,U,ids,mode='adapt'):
    assert mode in ('adapt','strict','one','fixed','individual') and U.dtype==bool
    n=len(order);m=len(ids)
    rank=np.empty(n,dtype=int);rank[order]=np.arange(n);pos=rank[ids]
    assert np.array_equal(pos[:K],np.arange(K)) and np.all(np.diff(pos)>0)
    d=1./(pos+1.);u=U[ids];g=score[ids];p=np.exp(g-g.max())
    assert np.isfinite(p).all()
    pr=np.lexsort((ids,-g))
    idx=pr[u[pr]]
    head=bool(u[:K].all())
    who=np.empty(0,int);q=np.empty(0);blocked=False;tau=0.
    if mode not in ('individual','strict'):
        if not head:
            who=np.flatnonzero(~u[:K]);q=np.ones(len(who))
        else:
            # h must be rank on the whole roster, including inactive candidates
            top=np.argsort(-score,kind='stable')[:K]
            active={v:i for i,v in enumerate(ids)}
            pairs=[(active[v],(K-h)/(K+1)) for h,v in enumerate(top) if not U[v] and v in active]
            pairs=pairs[:(1 if mode=='one' else 2)]
            if pairs:
                who=np.asarray([x[0] for x in pairs]);q=np.asarray([x[1] for x in pairs])
                tau,blocked=price(d,idx,float(q.sum()))
        if mode=='fixed':tau=.10
    I=np.eye(m)
    C=np.cumsum(I[idx],axis=0)
    if mode=='individual':C=C[:0]
    G=np.vstack((I,C));b=np.r_[d-.10,C@d-tau*np.arange(1,len(C)+1)]
    R=np.kron(G,d)
    if len(who):
        R=np.vstack((R,np.kron(I[who],(pos<K).astype(float))))
        b=np.r_[b,q]
    return rank,pos,d,p,R,b,who,q,tau,blocked,head

def solve(order,score,U,ids,mode='adapt',distribution=False):
    rank,pos,d,p,R,b,who,q,tau,block,head=problem(order,score,U,ids,mode)
    m=len(d);c=np.outer(p,d)
    sol=linprog(-c.ravel(),A_ub=-R,b_ub=-b,A_eq=eq(m),b_eq=np.ones(2*m),bounds=(0,None),
        method='highs-ds',options={'primal_feasibility_tolerance':1.e-9,'dual_feasibility_tolerance':1.e-9})
    if not sol.success:raise ArithmeticError(sol.message)
    Y=sol.x.reshape(m,m)
    res=max(0.,-Y.min(),Y.max()-1.,np.abs(Y.sum(0)-1).max(),np.abs(Y.sum(1)-1).max(),(b-R@sol.x).max())
    lam=np.maximum(0.,-sol.ineqlin.marginals)
    adjusted=c+(R.T@lam).reshape(m,m)
    ri,cj=linear_sum_assignment(-adjusted)
    dual=adjusted[ri,cj].sum()-b@lam;gap=dual+sol.fun
    M=np.column_stack([1./(rank+1),rank<1,rank<3,rank<K])
    M[ids]=Y@M[ids]
    shortfall=np.maximum(0.,q-M[ids[who],3])
    D=dict(tau=float(tau),requests=len(q),mass=float(q.sum()),blocked=int(block),
           allU=int(head),trigger=int(head and len(q)>0),multi=int(head and len(q)>1),
           max_loss=max(0.,float(np.max(d-M[ids,0]))),residual=float(res),abs_gap=abs(float(gap)),
           request_gap=float(shortfall.max(initial=0.)),active=m)
    if not np.isfinite(list(D.values())).all() or max(res,abs(gap),D['max_loss']-.10,D['request_gap'])>TOL:
        raise ArithmeticError(D)
    if distribution:
        weights,perms=decompose(Y)
        return M,D,(pos,weights,ids[perms])
    return M,D
