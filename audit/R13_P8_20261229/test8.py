"""Sealed single forward evaluation. Outcomes are not arguments of forecast."""
from history import *
import sys,lock8,allocate,bidir,merge,lightgbm as lgb
methods='base full brm globalmix pop recent path tree plain rich hybrid bprr adapt narrow sameSize strict fixed one noRec individual'.split()

def metrics(score):
    rank=np.empty(len(score),dtype=int)
    rank[np.argsort(-score,kind='stable')]=np.arange(1,len(score)+1)
    return np.column_stack([1./rank,rank<=1,rank<=3,rank<=10])

def forecast(X,b,trees):
    s=X[:,:8]@b[:8];U=X[:,8]==0
    base=np.argsort(-s,kind='stable')
    a,_=merge.predict(s,~U,b[8]);a.pop('det')
    scores={k:h.predict(X[:,:h.num_feature()],num_threads=2) for k,h in trees.items()}
    for k,z in scores.items():a[k]=metrics(z)
    worst=float((a['base'][:,0]-a['rich'][:,0]).max())
    alpha=.10/worst if worst>.10 else 1.
    a['hybrid']=a['base']+alpha*(a['rich']-a['base'])
    a['recent']=metrics(-X[:,3]);a['pop']=metrics(X[:,0])
    order=base[np.argsort(-X[base,7],kind='stable')]
    r=np.empty(len(order),dtype='int64');r[order]=np.arange(1,len(order)+1)
    a['path']=np.column_stack([1./r,r<=1,r<=3,r<=10])
    top={k:np.argsort(-v,kind='stable') for k,v in scores.items()}
    def core(k):
        z=np.zeros(len(s),bool);z[base[:10]]=True;z[top[k][:10]]=True
        return z
    def extend(z,k):
        z=z.copy();h=top[k];z[h[U[h]&~z[h]][:6]]=True
        return z
    old=core('tree');new=extend(old,'rich');alt=extend(old,'tree');mask=extend(core('plain'),'plain')
    assert np.all(~old|new) and old.sum()<=20 and new.sum()==alt.sum()<=26
    extra=dict(cover7=old,cover8=new,coverMatch=alt)
    diag={}
    a['bprr'],d=bidir.solve(base,scores['tree'],U)
    d['abs_gap']=abs(d['gap'])
    diag.update({'bprr_'+j:float(v) for j,v in d.items()})
    cache={}
    for k in ('adapt','narrow','sameSize','strict','fixed','one','noRec','individual'):
        chosen={'narrow':old,'sameSize':alt,'noRec':mask}.get(k,new)
        proxy='plain' if k=='noRec' else 'rich'
        mode=k if k in ('strict','fixed','one','individual') else 'adapt'
        ids=base[chosen[base]]
        key=(tuple(ids),proxy,mode)
        if k=='one' and not diag['adapt_multi']:key=(tuple(ids),proxy,'adapt')
        if key not in cache:
            cache[key]=allocate.solve(base,scores[proxy],U,ids,mode)
        a[k],d=cache[key]
        diag.update({k+'_'+j:float(v) for j,v in d.items()})
        if k=='adapt':
            extra['tau']=float(d['tau']);extra['blocked']=bool(d['blocked'])
    diag['new_solves']=len(cache)
    assert set(a)==set(methods)
    total=a['base'].sum(0)
    for k,z in a.items():
        assert z.shape==(len(s),4) and np.isfinite(z).all() and z.min()>=-1e-7 and z.max()<=1+1e-7
        assert np.max(np.abs(z.sum(0)-total))<1.e-7
    return a,extra,diag

def execute(site):
    assert not sys.flags.optimize and site in sites
    p=priv/(site+'.npz')
    assert not p.exists() and not (root/(site+'_test.json')).exists()
    r=dict(start=stamp(),lock=lock8.check());start=time.perf_counter();cpu=time.process_time()
    print('LOCK VERIFIED',site,r,flush=True)
    b=np.load(priv/(site+'.npy'),allow_pickle=False)
    trees={k:lgb.Booster(model_file=str(priv/(site+'_'+k+'.txt'))) for k in ('tree','plain','rich')}
    for k,h in trees.items():assert h.num_trees()==32 and h.feature_name()==names[:{'tree':13,'plain':8,'rich':19}[k]]
    rows=defaultdict(list);diag=defaultdict(list);m=0
    for S,t,u,ids,labels in stream(site,'test',r):
        X=S.features(ids,t,u)
        res,extra,d=forecast(X,b,trees)
        for v in labels:
            y,=np.flatnonzero(ids==v)
            U=bool(X[y,8]==0);assert U==(v not in S.allin[u])
            for k,z in dict(t=t,u=u,v=v,U=U).items():rows[k].append(z)
            for k,z in res.items():rows[k].append(z[y].copy())
            for k,z in extra.items():rows[k].append(z[y] if isinstance(z,np.ndarray) else z)
            for k,z in d.items():diag[k].append(z)
        m+=1
        if m%100==0:print(site,m,'lists',len(rows['t']),'queries',round(time.perf_counter()-start,3),'s',stamp(),flush=True)
    assert r['lock']==lock8.check() and all(len(x)==r['queries'] for x in rows.values())
    np.savez(p,**rows)
    r.update(rows_sha256=filehash(p),end=stamp(),seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
        audit={k:dict(mean=float(np.mean(a)),min=float(min(a)),max=float(max(a)),sum=float(np.sum(a)),positive=int(np.count_nonzero(np.array(a)>1e-7))) for k,a in diag.items()})
    write(root/(site+'_test.json'),r)
    print('SEALED',site,r['seconds'],r['end'],r['rows_sha256'],flush=True)
if __name__=='__main__':execute(sys.argv[1])
