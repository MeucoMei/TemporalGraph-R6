"""Sealed temporal evaluation and eligibility checks, one pass per site."""
from probe import *
from scipy.special import logsumexp
registration='4e364bd31db6bc70865aaee0396f7a7b5ba8fd79'
files=['protocol.md','inputs.json','events.py','self.py','self.json','probe.py','evaluate.py','inference.py','check.py','tests.json']+[s+'_fit.json' for s in sites]
metrics=['logp','mrr','hit1','hit3','hit10']
def bind():
    b=dict(registration=registration,public=hashes(files),private={})
    for name in ['self.json','tests.json']:
        z=read(R/name);assert z['status']=='PASS' and z['source']==hashes(z['source'])
    for s in sites:
        a=read(R/(s+'_fit.json'));assert a['stream']['site']==s and a['stream']['fit_sample']==a['stream']['sample_hash']
        assert a['code']==base()['code'] and a['parameters']==params
        assert set(a['models'])=={s+'_'+k+'.txt' for k in methods}
        for k,v in a['models'].items():assert hashf(P/k)==v
        b['private'].update(a['models'])
    assert len(b['private'])==24
    return b
def locked():
    l=read(R/'lock.json')
    assert l['binding']==bind()
    return hashf(R/'lock.json')
def metric(z):
    y=z.reshape(-1,20)
    higher=(y>y[:,0:1]).sum(axis=1);ties=(y==y[:,0:1]).sum(axis=1)
    h=np.r_[0,np.cumsum(1/np.arange(1,21))]
    ans=np.column_stack([y[:,0]-logsumexp(y,axis=1),(h[higher+ties]-h[higher])/ties]+[np.clip((k-higher)/ties,0.,1.) for k in (1,3,10)])
    assert np.isfinite(ans).all()
    return ans
def measure(site):
    start=time.perf_counter();r=base();r['lock']=locked();si=sites.index(site)
    assert read(R/'lock.json')['time']<r['start']
    path=P/(site+'.npz');rec=R/(site+'_score.json')
    assert not path.exists() and not rec.exists()
    X,meta,pairs,st=extract(site,1)
    dev=read(R/(site+'_fit.json'))
    assert st['fit_sample']==dev['stream']['fit_sample'] and st['skips'][0]==dev['stream']['skips'][0] and st['cuts']==dev['stream']['cuts']
    r['stream']=st
    g=signals(X,si,1);z=[];values=[]
    for k in methods:
        booster=gb.Booster(model_file=str(P/(site+'_'+k+'.txt')))
        pred=booster.predict(design(X,g,k),raw_score=True,num_threads=1)
        values.append(metric(pred));z.append(pred.reshape(-1,20))
    # Match information is private. (index, control ID, case and control profiles, signed signal difference)
    matched_rows=np.asarray([[i,c,*x,*y,d] for i,c,x,y,d in pairs],float).reshape(-1,29)
    summary=X[:,[30,41,42,43,44,50,51]].astype(np.int32)
    data=dict(meta=meta,signal=g,terms=summary,scores=np.stack(z),metrics=np.stack(values),matched=matched_rows)
    with path.open('xb') as h:np.savez_compressed(h,**data)
    assert r['lock']==locked()
    r.update(sha=hashf(path),end=now(),seconds=time.perf_counter()-start)
    save(rec,r)
    print('SEALED',site,len(meta),len(pairs),round(r['seconds'],3),now(),flush=True)
def audit(site):
    p=P/(site+'.npz');s=read(R/(site+'_score.json'));st=s['stream']
    assert s['sha']==hashf(p) and s['lock']==locked() and st['site']==site
    with np.load(p,allow_pickle=False) as o:d={k:o[k] for k in o.files}
    assert all(np.isfinite(v).all() for v in d.values())
    n=st['retained'];u,v,t=d['meta'].T
    assert len(u)==n==st['counts'][2]-st['skips'][1] and (t>st['cuts'][1]).all()
    assert (u!=v).all() and len(np.unique(d['meta'],axis=0))==n
    assert np.array_equal(np.lexsort((v,u,t)),np.arange(n))
    m,a,b,c,e,j,l=d['terms'].T.astype('int64')
    assert len(m)==20*n and np.allclose(j-l+(c*e-a*b)/np.maximum(1,m),d['signal'][0],rtol=1e-6,atol=1e-6)
    assert (j>=np.maximum(0,a+b-m)).all() and (l>=np.maximum(0,c+e-m)).all()
    assert (a+c<=m).all() and (b+e<=m).all()
    assert np.all(abs(d['signal'][:,m<2])<1e-6)
    assert d['scores'].shape==(4,n,20) and d['metrics'].shape==(4,n,5)
    for z,y in zip(d['scores'],d['metrics']):
        # Explicit two-pass enumeration of the uniform distribution over ties.
        ex=z-z[:,0:1]
        assert np.max(abs(-np.log(np.exp(ex).sum(axis=1))-y[:,0]))<1e-12
        j=(ex>0).sum(axis=1);k=(ex==0).sum(axis=1)
        mass=((np.arange(20)>=j[:,None])&(np.arange(20)<(j+k)[:,None]))/k[:,None]
        assert np.max(abs(np.column_stack([mass@(1/np.arange(1,21))]+[mass[:,:i].sum(axis=1) for i in (1,3,10)])-y[:,1:]))<1e-12
    w=d['matched'];ii=w[:,0].astype(int)
    assert len(np.unique(ii))==len(ii)==st['matches'] and (ii<n).all() and (ii>=0).all()
    assert np.all(w[:,1]!=v[ii]) and np.all(w[:,1]!=u[ii]) and np.all(w[:,14]==w[:,27]) and (w[:,14]>=2).all()
    assert np.array_equal(w[:,14],m[::20][ii])
    assert np.array_equal(np.floor(w[:,2:7]),np.floor(w[:,15:20]))
    def change(cols):
        ar,br,ap,bp=np.rint(np.exp2(cols)-1).T
        return (ar*br-ap*bp)/w[:,14]
    # Implied difference in the two integer joint counts must be integral.
    gap=w[:,28]+change(w[:,10:14])-change(w[:,23:27])
    assert np.allclose(gap,np.rint(gap),rtol=0,atol=1e-8)
    return d,st
if __name__=='__main__':
    arg=sys.argv[1]
    if arg=='lock':
        assert not any((P/(s+'.npz')).exists() or (R/(s+'_score.json')).exists() for s in sites)
        b=bind();save(R/'lock.json',dict(time=now(),binding=b));print(locked())
    elif arg=='audit':
        h=locked()
        for s in sites:audit(s)
        save(R/'gate.json',dict(time=now(),status='PASS',lock=h,hashes=hashes([s+'_score.json' for s in sites])))
        print('PASS')
    else:measure(arg)
