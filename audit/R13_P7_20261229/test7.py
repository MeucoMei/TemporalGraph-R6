"""Outcome-free forecast. Score looks up outcomes only after all policies are formed."""
from history import *
import sys,lock7,bidir,merge,stat7,lightgbm as lgb
def metrics(score):
    rank=np.empty(len(score),dtype='int64')
    rank[np.argsort(-score,kind='stable')]=np.arange(1,len(score)+1)
    return np.column_stack([1./rank,rank<=1,rank<=3,rank<=10])
def forecast(X,b,trees):
    s=X[:,:8]@b[:8];U=X[:,8]==0
    base=np.argsort(-s,kind='stable')
    a,d=merge.predict(s,~U,b[8]);a.pop('det')
    scores={k:h.predict(X[:,:h.num_feature()],num_threads=2) for k,h in trees.items()}
    for k,z in scores.items():a[k]=metrics(z)
    worst=max(0.,float((a['base'][:,0]-a['tree'][:,0]).max()))
    ratio=.10/worst if worst>.10 else 1.
    a['hybrid']=a['base']+ratio*(a['tree']-a['base'])
    a['recent']=metrics(-X[:,3]);a['pop']=metrics(X[:,0])
    order=base[np.argsort(-X[base,7],kind='stable')]
    r=np.empty(len(order),dtype='int64');r[order]=np.arange(1,len(order)+1)
    a['path']=np.column_stack((1./r,r<=1,r<=3,r<=10))
    diag={}
    for k,mode in [('bprr','prefix'),('individual','individual'),('total','total'),('noRec','prefix')]:
        proxy=scores['plain' if k=='noRec' else 'tree']
        a[k],q=bidir.solve(base,proxy,U,mode)
        q['abs_gap']=abs(q['gap'])
        diag.update({k+'_'+key:float(v) for key,v in q.items()})
    assert set(a)==set(stat7.methods)
    total=a['base'].sum(0)
    for k,z in a.items():
        assert z.shape==(len(s),4) and np.isfinite(z).all() and z.min()>=-1e-7 and z.max()<=1+1e-7
        assert np.max(abs(z.sum(0)-total))<1e-7
        delta=z[:,0]-a['base'][:,0]
        diag[k+'_loss']=max(0.,float(-delta.min()))
        if k in ('bprr','individual','total','noRec','brm','globalmix','hybrid'):assert diag[k+'_loss']<=.1+1e-7
        if k in ('brm','globalmix','full'):assert delta[U].max(initial=0)<=1e-7
    diag['U_possible_up']=float(np.any(a['bprr'][U,0]-a['base'][U,0]>1e-8))
    diag['opportunity']=float(np.any(~U))
    diag['nonidentical_total']=float(np.max(np.abs(a['total'][:,0]-a['bprr'][:,0]))>1e-7)
    diag['nonidentical_individual']=float(np.max(np.abs(a['individual'][:,0]-a['bprr'][:,0]))>1e-7)
    return a,diag
def execute(site):
    assert not sys.flags.optimize
    p=priv/(site+'.npz')
    assert not p.exists() and not (root/(site+'_test.json')).exists()
    r=dict(start=stamp(),lock=lock7.check());start=time.perf_counter();cpu=time.process_time()
    print('LOCK VERIFIED',site,r,flush=True)
    b=np.load(priv/(site+'.npy'),allow_pickle=False)
    trees={name:lgb.Booster(model_file=str(priv/(site+'_'+name+'.txt'))) for name in ('tree','plain')}
    for k,h in trees.items():assert h.num_trees()==32 and h.feature_name()==names[:13 if k=='tree' else 8]
    rows={k:[] for k in ('t','u','v','U',*stat7.methods)};diag={};m=0
    for S,t,u,ids,labels in stream(site,'test',r):
        X=S.features(ids,t,u)
        res,d=forecast(X,b,trees)
        for v in labels:
            y,=np.flatnonzero(ids==v)
            U=bool(X[y,8]==0);assert U==(v not in S.allin[u])
            for k,z in dict(t=t,u=u,v=v,U=U).items():rows[k].append(z)
            for k in res:rows[k].append(res[k][y].copy())
            for k,z in d.items():diag.setdefault(k,[]).append(z)
        m+=1
        if m%200==0:print(site,m,'lists',len(rows['t']),'queries',round(time.perf_counter()-start,3),'s',stamp(),flush=True)
    assert r['lock']==lock7.check() and all(len(x)==r['queries'] for x in rows.values())
    np.savez(p,**rows)
    r.update(rows_sha256=filehash(p),end=stamp(),seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
      audit={k:dict(mean=float(np.mean(a)),min=float(min(a)),max=float(max(a)),positive=int(np.count_nonzero(np.array(a)>1e-7))) for k,a in diag.items()})
    write(root/(site+'_test.json'),r)
    print('SEALED',site,r['seconds'],r['end'],r['rows_sha256'],flush=True)
if __name__=='__main__':execute(sys.argv[1])
