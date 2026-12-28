"""P4 registered directional analysis. Fixed lists and observed graph seeds."""
import numpy as np
NAMES=['J','K','G0','GV']
MASKS=['all','b0','b1','00','01','10','11']
TARGETS=[a+j for a in ('J','K') for j in ('','_loss_b0','_b1','_00_minus_01')]
def masks(bits):
    b=bits[:,0].astype(bool)
    a=bits[:,1:].any(1)
    return np.array([np.ones_like(b),~b,b,~b&~a,~b&a,b&~a,b&a])
def effects(d,stage,p):
    g,h,G,H=[d[stage+'_'+k][:,:,p] for k in ('DR','H_DR','DRV','H_DRV')]
    X=np.stack([G-g,H-h,g-h,G-H])
    assert abs(X[2]-X[3]-X[1]+X[0]).max()<1e-13
    return X
def draws(d):
    rng=np.random.default_rng(13003)
    ids=[np.unique(d[k],return_inverse=True)[1].ravel() for k in ('src','dst','block')]
    for b in range(125):
        w=np.ones((16,len(ids[0])))
        for ix in ids:w*=rng.exponential(size=(16,int(ix.max())+1))[:,ix]
        z=rng.exponential(size=(16,3));z/=z.sum(1,keepdims=True)
        yield w,z
def estimate(X,M,w,z):
    # [contrast,seed,query], [mask,query], [draw,query], [draw,seed]
    a=np.einsum('bs,csq->bcq',z,X)
    weights=M[None]*w[:,None]
    den=weights.sum(-1)
    vals=np.einsum('bmq,bcq->bmc',weights,a)/np.where(den>0,den,np.nan)[:,:,None]
    return np.concatenate([vals,vals[:,2:3]-vals[:,1:2]],axis=1)
def direction(vals):
    return np.stack([col for k in (0,1) for col in (vals[:,0,k],-vals[:,1,k],vals[:,2,k],vals[:,3,k]-vals[:,4,k])],axis=1)
def safe(v):
    return float(v) if np.isfinite(v) else None
def analyze(d,V):
    n=len(d['q']);cond=[];directions=[];omits=[];decision={}
    for part in ('early','late'):
        for p,pool in enumerate(('ordinary','difficult')):
            key=dict(stage=part,pool=pool)
            X=effects(d,part,p);M=masks(V[:,p])
            assert np.all(M[3:].sum(0)==1) and np.array_equal(M[2],d['reverse'])
            w0=np.ones((1,n));z0=np.ones((1,3))/3
            obs=estimate(X,M,w0,z0)
            sim=[]
            for w,z in draws(d):
                result=estimate(X,M,w,z)
                if not sim:
                    for i,m in enumerate(M):
                        if not m.any():continue
                        alt=(X[:,:,m]*w[0,m]*z[0,:,None]).sum((1,2))/w[0,m].sum()
                        assert np.max(abs(result[0,i]-alt))<1e-11
                sim.append(result)
            sim=np.concatenate(sim)
            lo,hi=np.quantile(sim,[.025,.975],axis=0)
            for m,group in enumerate(MASKS+['b1_minus_b0']):
                for k,name in enumerate(NAMES):
                    point=obs[0,m,k];number=int(M[m].sum()) if m<7 else None
                    cond.append(dict(**key,group=group,contrast=name,n=number,estimate=safe(point),weighted=(safe(point*number/n) if number else (None if number is None else 0)),q025=safe(lo[m,k]),q975=safe(hi[m,k])))
            for sub in ([1,2],[3,4,5,6]):
                assert np.max(abs(np.nansum(obs[0,sub,:]*M[sub].sum(1)[:,None]/n,axis=0)-obs[0,0]))<1e-11
            point=direction(obs)[0];s=direction(sim)
            sd=s.std(0,ddof=1);active=np.isfinite(sd)&(sd>1e-15)
            q95=float(np.quantile(np.max(np.abs((s[:,active]-point[active])/sd[active]),axis=1),.95)) if active.any() else np.nan
            lower=point-q95*sd;upper=point+q95*sd
            valid=bool(active.all() and np.all(M.sum(1)>0))
            ok=bool(valid and np.all(lower>0))
            for i,lab in enumerate(TARGETS):
                directions.append(dict(**key,target=lab,estimate=safe(point[i]),lo=safe(np.quantile(s[:,i],.025)),hi=safe(np.quantile(s[:,i],.975)),sd=safe(sd[i]),critical=safe(q95),active=int(active[i]),lower=safe(lower[i]) if active[i] else None,upper=safe(upper[i]) if active[i] else None,positive_lower=int(active[i] and lower[i]>0),complete_family=valid))
            for what,C in [('block',12),('seed',3)]:
                for j in range(C):
                    qw=w0 if what=='seed' else (d['block']!=j).astype(float)[None]
                    sw=z0 if what=='block' else ((np.arange(3)!=j)/2.)[None]
                    y=direction(estimate(X,M,qw,sw))[0]
                    omits.append(dict(**key,omit=what,index=j,remaining=int(qw.sum()),**{k:safe(t) for k,t in zip(TARGETS,y)}))
            decision[part+'_'+pool]=dict(role='primary' if (part,p)==('early',1) else 'sensitivity',counts=dict(zip(MASKS,M.sum(1).tolist())),critical=safe(q95),supported=int(np.sum(active&(lower>0))),status=('SUPPORTED' if ok else 'NOT_CONFIRMED') if valid else 'INCOMPLETE')
    return cond,directions,omits,decision
