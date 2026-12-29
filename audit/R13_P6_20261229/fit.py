from history import *
import sys, scipy, scipy.optimize as so, lightgbm as lgb,platform
def objective(beta,X):
    z=(X@beta).reshape(len(X)//101,101)
    z-=z.max(1,keepdims=True)
    p=np.exp(z);normal=p.sum(1)
    val=(np.log(normal)-z[:,0]).mean()+.00005*(beta@beta)
    p/=normal[:,None];p[:,0]-=1.
    return val,(p.ravel()@X)/len(z)+.0001*beta
def fit(site):
    assert not (root/'lock.json').exists()
    env=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,lightgbm=lgb.__version__)
    r=dict(start=stamp(),env=env,features=names,code={f:filehash(root/f) for f in ['fit.py','history.py','protocol.md']})
    print('PREP',site,r,flush=True);tic=time.perf_counter()
    rng=np.random.Generator(np.random.PCG64(1306))
    n=read(root/'sources'/'positive_time.json')[keys[site]]['warm_first_role_unique'][1]
    X=np.empty((n*101,len(names)));j=0;h=hashlib.sha256()
    for S,t,u,ids,labels in stream(site,'dev',r):
        for v in labels:
            k,=np.flatnonzero(ids==v)
            draw=rng.choice(len(ids)-1,100,replace=False)
            neg=ids[draw+(draw>=k)]
            sub=np.r_[v,neg]
            assert len(np.unique(sub))==101
            digest(h,sub);X[j:j+101]=S.features(sub,t);j+=101
    assert j==len(X) and np.isfinite(X).all()
    r.update(sample_sha256=h.hexdigest(),development_seconds=time.perf_counter()-tic)
    print('FIT',site,r['queries'],r['development_seconds'],flush=True)
    sol=so.minimize(objective,np.zeros(X.shape[1]),args=(X,),jac=True,bounds=[(None,None)]*8+[(0.,None)],
        method='L-BFGS-B',options=dict(maxiter=500,ftol=1e-12,gtol=1e-7))
    assert sol.success and sol.x[-1]>=0 and np.isfinite(sol.x).all(),sol.message
    r.update(softmax=dict(iterations=int(sol.nit),objective=float(sol.fun),converged=bool(sol.success),status=str(sol.message)),
        linear_seconds=time.perf_counter()-tic-r['development_seconds'])
    b=priv/(site+'.npy');tree=priv/(site+'.txt')
    assert not b.exists() and not tree.exists()
    np.save(b,sol.x)
    y=np.zeros(len(X),dtype='int32');y[::101]=1
    p=dict(objective='lambdarank',learning_rate=.1,num_leaves=15,min_data_in_leaf=20,seed=1306,
           deterministic=True,force_col_wise=True,num_threads=2,verbosity=-1)
    data=lgb.Dataset(X,label=y,group=np.full(n,101,dtype='int32'),feature_name=names)
    model=lgb.train(p,data,num_boost_round=32);assert model.num_trees()==32
    model.save_model(str(tree))
    r.update(tree_parameters=p,rounds=32,models={f.name:filehash(f) for f in (b,tree)},end=stamp(),seconds=time.perf_counter()-tic)
    r['tree_seconds']=r['seconds']-r['development_seconds']-r['linear_seconds']
    write(root/(site+'_fit.json'),r);print('SEALED',site,r['end'],r['seconds'],flush=True)
if __name__=='__main__':fit(sys.argv[1])
