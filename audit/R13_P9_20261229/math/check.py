"""Independent alternative formulation, scenario extrema and recoverability."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import net,allocate
from history import *
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
def independent(base,rich,U,ids,P,A,mode):
    # Explicit variables for the expected RR and top-K vector and absolute budget t.
    m=len(ids);R=np.argsort(base)[ids]+1;v=1/R;u=U[ids]
    _,_,_,_,_,_,who,q,t0,_,_=allocate.problem(base,rich,U,ids)
    W=P[:,ids]
    if mode=='mean':W=W.mean(axis=0,keepdims=True)
    x=m*m;z=x+m;y=z+m;r=y+2
    E=[];D=[];rhs=[];c=np.zeros(r);c[-1]=-1;c[-2]=0 if mode=='zero' else .10
    for i in range(m):
        a=np.zeros(r);a[i*m:i*m+m]=1;E.append(a)
        a=np.zeros(r);a[i:x:m]=1;E.append(a)
    for i in range(m):
        a=np.zeros(r);a[i*m:i*m+m]=v;a[x+i]=-1;E.append(a)
        a=np.zeros(r);a[i*m:i*m+10]=1;a[z+i]=-1;E.append(a)
    new=np.array(sorted(np.flatnonzero(u),key=lambda i:(-rich[ids[i]],ids[i])),int)
    for j in range(1,len(new)+1):
        a=np.zeros(r);a[x+new[:j]]=-1;a[-2]=-j;D.append(a);rhs.append(-v[new[:j]].sum())
    for w in W:
        a=np.zeros(r);a[x:z]=-w;a[-1]=1;D.append(a);rhs.append(-w@A[ids,0])
        if mode!='free':
            for j,k in [(x,0),(z,3)]:
                a=np.zeros(r);a[j:j+m]=-w*u;D.append(a);rhs.append(-(w*u)@A[ids,k])
    bounds=[(0,None)]*x+[(max(0,j-.10),None) for j in v]+[(dict(zip(who,q)).get(i,0.),None) for i in range(m)]+[(t0,.1),(-1.,1.)]
    sol=linprog(c,A_ub=csr_matrix(D),b_ub=rhs,A_eq=csr_matrix(E),b_eq=np.repeat([1.,0.],2*m),bounds=bounds,method='highs-ipm',options={'ipm_optimality_tolerance':1.e-11,'primal_feasibility_tolerance':1.e-9,'dual_feasibility_tolerance':1.e-9})
    assert sol.success,sol.message
    return -sol.fun+c[-2]*t0
def run():
    from itertools import permutations
    rng=np.random.default_rng(1709)
    err=[];convex=[];modes='net mean free zero'.split();ncase=0;nmove=0;vertices=0
    for j in range(48):
        n=22;base=rng.permutation(n);U=rng.random(n)>.42
        if j%3==0:U[base[:10]]=True;U[base[10:12]]=False
        if j==44:U[:]=False
        if j==45:U[:]=True
        ids=base[:12];rich=rng.normal(size=n)
        if j%3==0:rich[base[10:12]]=5
        if j==46:rich[:]=0.
        P=net.opinions(rich,rich+rng.normal(size=n),rich*.8)
        A,d=allocate.solve(base,rich,U,ids)
        bundle=net.setup(base,rich,U,ids,P,A)
        for mode in modes:
            B,g=net.decision(bundle,A,mode)
            alt=independent(base,rich,U,ids,P,A,mode)
            err.append(abs(g['net']-alt))
            nmove+=int(g['moved']);ncase+=1
            if mode=='net':
                for r in range(100):
                    w=rng.dirichlet([1]*3)@P
                    convex.append(min(w@(B[:,0]-A[:,0])-g['price']-g['net'],(w*U)@(B[:,0]-A[:,0]),(w*U)@(B[:,3]-A[:,3])))
                # Check the distributional shift bound against independent simplex points.
                for r in range(30):
                    w=P[0];a=rng.dirichlet(np.ones(n));dd=B[:,0]-A[:,0]
                    assert (a-w)@dd>=-np.ptp(dd)*abs(a-w).sum()/2-1.e-12
        for ix in permutations(range(4)):
            rr=np.array([1,.5,1/3,.25]);v=rr[list(ix)]-rr
            assert abs(np.maximum(v,0).sum()-np.maximum(-v,0).sum())<1e-12
            vertices+=1
    assert max(err)<1.e-7 and min(convex)>=-1.e-7
    write(root/'math/check.json',dict(time=stamp(),status='PASS',test=filehash(Path(__file__)),code=filehash(root/'net.py'),alternative_lp=ncase,changed=nmove,max_difference=max(err),mixture_checks=len(convex),min_slack=min(convex),shift_checks=48*30,distinct_toy_permutations=24,repeated_mass_checks=vertices))
if __name__=='__main__':run()
