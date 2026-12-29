from history import *
import sys, scipy, scipy.optimize as so, lightgbm as lgb,platform,gc
def objective(beta,X,y):
    z=(X@beta).reshape(len(X)//101,101)
    z-=z.max(1,keepdims=True)
    p=np.exp(z);normal=p.sum(1)
    val=(np.log(normal)-(z*y).sum(1)).mean()+.00005*(beta@beta)
    p/=normal[:,None];p-=y
    return val,(p.ravel()@X)/len(z)+.0001*beta
def fit(site):
    assert not sys.flags.optimize and not (root/'lock.json').exists()
    env=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,lightgbm=lgb.__version__)
    r=dict(start=stamp(),env=env,features=names,code={f:filehash(root/f) for f in ['fit.py','history.py','protocol.md']})
    print('PREP',site,r,flush=True);tic=time.perf_counter()
    rng=np.random.Generator(np.random.PCG64(1308))
    n=read(root/'sources/structure10.json')[site]['warm_first_role_unique'][1]
    X=np.empty((n*101,len(names)));y=np.zeros(n*101,dtype='int32');j=0;h=hashlib.sha256()
    for S,t,u,ids,labels in stream(site,'dev',r):
        for v in labels:
            k,=np.flatnonzero(ids==v)
            draw=rng.choice(len(ids)-1,100,replace=False)
            neg=ids[draw+(draw>=k)]
            sub=rng.permutation(np.r_[v,neg]);assert len(np.unique(sub))==101
            digest(h,sub);X[j:j+101]=S.features(sub,t,u);y[j:j+101]=sub==v;j+=101
    del S;gc.collect()
    assert j==len(X) and np.isfinite(X).all() and np.all(y.reshape(n,101).sum(1)==1)
    r.update(sample_sha256=h.hexdigest(),development_seconds=time.perf_counter()-tic)
    print('FIT',site,r['queries'],r['development_seconds'],flush=True)
    sol=so.minimize(objective,np.zeros(9),args=(np.ascontiguousarray(X[:,:9]),y.reshape(n,101)),jac=True,bounds=[(None,None)]*8+[(0.,None)],
        method='L-BFGS-B',options=dict(maxiter=500,ftol=1e-12,gtol=1e-7))
    assert sol.success and sol.x[-1]>=0 and np.isfinite(sol.x).all(),sol.message
    r.update(softmax=dict(iterations=int(sol.nit),objective=float(sol.fun),converged=bool(sol.success),status=str(sol.message)),
        linear_seconds=time.perf_counter()-tic-r['development_seconds'])
    b=priv/(site+'.npy');assert not b.exists()
    np.save(b,sol.x);art={b.name:filehash(b)}
    p=dict(objective='lambdarank',learning_rate=.1,num_leaves=15,min_data_in_leaf=20,seed=1308,
           deterministic=True,force_col_wise=True,num_threads=2,verbosity=-1)
    for mode,k in [('tree',13),('plain',8),('rich',19),('plus',24),('specialist',24)]:
        t0=time.perf_counter()
        tree=priv/(site+'_'+mode+'.txt');assert not tree.exists()
        if mode=='specialist':
            keep=X[:,8].reshape(n,101)==0
            mask=(y.reshape(n,101)*keep).sum(axis=1).astype(bool)&(keep.sum(1)>1)
            keep[~mask]=False
            g=keep.sum(1)[mask].astype('int32')
            keep=keep.ravel()
            r['specialist']=dict(groups=int(len(g)),neg=int(keep.sum()-len(g)),min_neg=int(g.min())-1,max_neg=int(g.max())-1)
            assert len(g)>0 and y[keep].sum()==len(g)
            data=lgb.Dataset(X[keep],label=y[keep],group=g,feature_name=names)
        else:
            data=lgb.Dataset(np.ascontiguousarray(X[:,:k]),label=y,group=np.full(n,101,dtype='int32'),feature_name=names[:k])
        model=lgb.train(p,data,num_boost_round=32);assert model.num_trees()==32
        model.save_model(str(tree));art[tree.name]=filehash(tree)
        r[mode+'_seconds']=time.perf_counter()-t0
        print('LOCKED_MODEL',site,mode,r[mode+'_seconds'],flush=True)
        del data,model
    r.update(tree_parameters=p,rounds=32,models=art,end=stamp(),seconds=time.perf_counter()-tic)
    write(root/(site+'_fit.json'),r);print('SEALED',site,r['end'],r['seconds'],flush=True)
if __name__=='__main__':fit(sys.argv[1])
