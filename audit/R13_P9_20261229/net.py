"""P9. One continuous robust improvement on the P8 quota-feasible assignment.
All inputs are produced before looking up the next recipient.
"""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
from allocate import eq, problem
def opinions(rich,tree,full):
    x=np.stack([rich,tree,full])
    x=np.exp(x-x.max(1,keepdims=True))
    return x/x.sum(1,keepdims=True)

def setup(base,rich,U,ids,P,A):
    rank,pos,d,_,R,b,who,q,t0,block,head=problem(base,rich,U,ids)
    m=len(d);rr=np.outer(np.ones(m),d)
    M=np.column_stack((d,pos<1,pos<3,pos<10))
    u=U[ids]; a=int(u.sum())
    p=P[:,ids]
    assert np.all(p>=0) and np.max(abs(P.sum(1)-1))<1e-10
    return (ids,d,R,b,who,q,t0,M,u,a,p,A[ids],rank)

def _decision(bundle,A,mode='net',details=False,scale=1.):
    assert mode in ('net','mean','free','zero')
    ids,d,R,b,who,q,t0,M,u,a,p,H,rank=bundle
    m=len(d);n=m*m
    price=0. if mode=='zero' else .10
    W=p if mode!='mean' else p.mean(axis=0,keepdims=True)
    # Decision vector consists of assignment, t-t0, and epigraph variable z (hypograph of gain).
    rows=len(b)+len(W)*(1+2*(mode!='free'))
    G=np.zeros((rows,n+2));h=np.zeros(rows)
    G[:len(b),:n]=R;h[:len(b)]=b
    G[m:m+a,n]=np.arange(1,a+1)
    i=len(b)
    for w in W:
        G[i,:n]=np.outer(w,d).ravel()
        G[i,-1]=-1.;h[i]=w@H[:,0];i+=1
        if mode!='free':
            for k in (0,3):
                G[i,:n]=np.outer(w*u,M[:,k]).ravel()
                h[i]=(w*u)@H[:,k];i+=1
    assert i==rows
    # Scale small proxy coefficients without changing any original inequality.
    factor=1./np.maximum(1e-80,abs(G[:,:n]).max(axis=1))
    factor[:len(b)]=1.
    factor[len(b)::(1 if mode=='free' else 3)]=np.minimum(factor[len(b)::(1 if mode=='free' else 3)],100.)
    # An identical affine shift on each assignment row keeps the tiny
    # coefficients visible to HiGHS even for highly concentrated scenarios.
    for k in range(len(b),rows):
        shift=G[k,:n].max()/8
        G[k,:n]+=shift;h[k]+=shift*m
    factor[len(b):]*=scale
    c=np.zeros(n+2);c[-2:]=[price,-1.]
    BB=np.pad(eq(m),((0,0),(0,2)))
    rhs=np.ones(2*m)
    ub=np.r_[np.full(n,np.inf),.10-t0,1.]
    lb=np.r_[np.zeros(n+1),-1.]
    sol=linprog(c,A_ub=csr_matrix(-G*factor[:,None]),b_ub=-h*factor,A_eq=csr_matrix(BB),b_eq=rhs,
        bounds=np.column_stack((lb,ub)),method='highs-ds',
        options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    if not sol.success:raise ArithmeticError(sol.message)
    x=sol.x;Y=x[:n].reshape(m,m);B=Y@M
    # Independently evaluate dual bound by minimizing Lagrangian over
    # assignment matrices and the two bounded scalars.
    from scipy.optimize import linear_sum_assignment
    lam=np.maximum(0.,-sol.ineqlin.marginals*factor)
    red=c-G.T@lam
    C=red[:n].reshape(m,m)
    lower=h@lam+C[linear_sum_assignment(C)].sum()+np.minimum(red[-2:]*lb[-2:],red[-2:]*ub[-2:]).sum()
    obj=-float(sol.fun)
    res=max(0.,float(np.max(h-G@x)),abs(BB@x-rhs).max(),(lb-x).max(),(x-ub).max())
    fallback=obj<=1e-9
    if fallback:B=H.copy()
    t=t0
    if a:
        prefix=R[m:m+a].reshape(a,m,m)[:,:,0]
        t=max(t0,float(np.max(prefix@(d-B[:,0])/np.arange(1,a+1))))
    g=B-H
    Wgain=W@g[:,0]
    val=Wgain.min()-price*(t-t0)
    loss=max(0.,(d-B[:,0]).max())
    short=max(0.,(q-B[who,3]).max(initial=0.))
    safety=min(0.,float(np.min((W*u)@g[:,[0,3]])))
    # Anchor is a separately feasible solution, so certify the returned solution directly.
    gap=abs(val+lower)
    if not fallback:gap=max(gap,abs(obj+lower),abs(val-obj))
    res=max(res,t-.10,short,loss-.1,-val,0 if mode=='free' else -safety)
    diag=dict(row_scale=scale,residual=res,abs_gap=gap,max_loss=loss,request_gap=short,
        guard_shortfall=-safety,tau=t,premium=t-t0,price=price*(t-t0),
        min_rr=float((p@g[:,0]).min()),avg_rr=float((p@g[:,0]).mean()),net=val,
        fallback=float(fallback),active=float(not fallback),moved=float(abs(g).max()>1e-7),
        worst_U_RR=float(((p*u)@g[:,0]).min()),worst_U_H10=float(((p*u)@g[:,3]).min()))
    if max(gap,res)>1.e-7 or not np.isfinite(list(diag.values())).all(): raise ArithmeticError(diag)
    out=A.copy();out[ids]=B
    if details:return out,diag,(G,h,c,lb,ub,x)
    return out,diag


def decision(bundle,A,mode='net',details=False):
    for scale in (1.,.125,8.):
        try:return _decision(bundle,A,mode,details,scale)
        except ArithmeticError as exc:
            print('NUMERICAL_FAILURE',mode,scale,str(exc),flush=True)
            if scale==8.:raise
