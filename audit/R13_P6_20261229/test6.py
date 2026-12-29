"""Frozen test. Produce predictions BEFORE looking up the target in the scoring function."""
from history import *
import sys,lock,merge,statistics6,lightgbm as lgb
def audit_scores(res,d,n):
    assert max(d['max_brm_loss'],d['max_det_loss'],d['max_global_loss'])<=.1+1e-10
    assert d['max_draw_loss']<=.5+1e-10
    assert np.isfinite(list(d.values())).all()
    total=np.array([0.,min(n,1),min(n,3),min(n,10)])
    total[0]=res['base'][:,0].sum()
    for a in res.values():
        assert a.shape==(n,4) and np.isfinite(a).all() and a.min()>=-1e-10 and a.max()<=1+1e-10
        assert np.max(abs(a.sum(0)-total))<1e-10
def forecast(X,b,x,tree):
    assert X.shape[1]==9 and np.isfinite(X).all()
    V=X[:,8].astype(bool)
    s=X[:,:8]@b[:8];other=X[:,:8]@x[:8]
    res,d=merge.predict(s,V,b[8]);audit_scores(res,d,len(X))
    ext,e=merge.predict(other,V,x[8]);audit_scores(ext,e,len(X))
    res.update({'x'+name:ext[name] for name in ('base','full','brm')})
    # All columns aligned with ascending public secondary key.
    aux={'pop':(X[:,0],),'recent':(-X[:,3],),'reverse':(X[:,8],s),'path':(X[:,7],s),
        'lgbm':(tree.predict(X,num_threads=2),)}
    assert np.isfinite(aux['lgbm'][0]).all()
    assert (set(res)|set(aux))==set(statistics6.METHODS)
    return res,aux,{**d,**{'x_'+k:z for k,z in e.items()},'has_mark':float(V.any())}
def score(ids,answer,res,aux):
    y,=np.flatnonzero(ids==answer)
    out={k:a[y].copy() for k,a in res.items()}
    for name,cols in aux.items():
        # Only compute the designated entry of the stable rank vector.
        a=cols[0];ahead=a>a[y];tie=a==a[y]
        if len(cols)>1:
            b=cols[1];ahead|=tie&(b>b[y]);tie&=b==b[y]
        r=1+int(ahead.sum())+int(tie[:y].sum())
        assert 1<=r<=len(ids)
        out[name]=[1./r,float(r<=1),float(r<=3),float(r<=10)]
    return out
def execute(site):
    assert not sys.flags.optimize
    p=priv/(site+'.npz')
    assert not p.exists() and not (root/(site+'_test.json')).exists()
    r=dict(start=stamp(),lock=lock.check());start=time.perf_counter();cpu=time.process_time()
    print('LOCK VERIFIED',site,r,flush=True)
    other,=set(keys)-{site}
    b,x=[np.load(priv/(k+'.npy'),allow_pickle=False) for k in [site,other]]
    tree=lgb.Booster(model_file=str(priv/(site+'.txt')))
    assert tree.num_trees()==32 and tree.feature_name()==names
    rows={k:[] for k in ('t','u','v',*statistics6.METHODS)};diag={};m=0;slots=0
    for S,t,u,ids,labels in stream(site,'test',r):
        res,aux,d=forecast(S.features(ids,t),b,x,tree)
        slots+=len(ids)
        for v in labels:
            row=score(ids,v,res,aux)
            for k,z in dict(t=t,u=u,v=v,**row).items():rows[k].append(z)
            for k,z in d.items():diag.setdefault(k,[]).append(z)
        m+=1
        if m%500==0:print(site,m,'lists',len(rows['t']),'queries',slots,'slots',round(time.perf_counter()-start,3),'s',stamp(),flush=True)
    assert r['lock']==lock.check() and all(len(x)==r['queries'] for x in rows.values())
    np.savez(p,**rows)
    r.update(rows_sha256=filehash(p),scored_slots=slots,end=stamp(),seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
        safety={k:dict(mean=float(np.mean(a)),max=float(max(a)),positive=int(np.count_nonzero(np.array(a)>0))) for k,a in diag.items()})
    write(root/(site+'_test.json'),r)
    print('SEALED',site,r['seconds'],r['end'],r['rows_sha256'],flush=True)
if __name__=='__main__':execute(sys.argv[1])
