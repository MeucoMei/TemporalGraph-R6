from history import *
import lock10,stat10
def audit(site,lock):
    rec=read(root/(site+'_test.json'))
    assert rec['lock']==lock
    f=priv/(site+'.npz')
    assert filehash(f)==rec['sha256']
    with np.load(f,allow_pickle=False) as z:r=dict(z)
    n=rec['queries'];assert all(len(v)==n and np.isfinite(v).all() for v in r.values())
    pos=0;blocks=sorted((priv/(site+'_blocks')).glob('*.npz'));assert len(blocks)==len(rec['blocks'])
    for k,h in zip(blocks,rec['blocks']):
        assert filehash(k)==h
        stop=int(k.stem)
        with np.load(k,allow_pickle=False) as z:
            assert set(z.files)==set(r) and stop>pos
            for key in z.files:assert np.array_equal(z[key],r[key][pos:stop])
        pos=stop
    assert pos==n
    a,meta=ingest(site);cut=meta['cut_seconds'][-1]
    hist=defaultdict(set);active=set();j=0;slots=0
    qh=hashlib.sha256();ch=hashlib.sha256()
    import itertools
    order=sorted(set(map(int,a[:,1])),key=lambda k:sha(('P8|'+str(k)).encode('ascii')))
    for t,g in itertools.groupby(a,key=lambda x:int(x[2])):
        pairs=set((int(y[0]),int(y[1])) for y in g)
        if t>cut:
            by=defaultdict(list)
            for u,v in pairs:
                if u in hist and v in active and v not in hist[u]:by[u].append(v)
            for u in sorted(by):
                legal=active-hist[u]-{u}
                cand=[v for v in order if v in legal]
                digest(ch,[t,u]);digest(ch,cand)
                for v in sorted(by[u]):
                    U=u not in hist.get(v,())
                    assert (u,v,t,U)==tuple(r[k][j] for k in ('u','v','t','U')) and v in legal
                    digest(qh,[t,u,v,U]);slots+=len(cand);j+=1
        for u,v in pairs:hist[u].add(v);active.add(v)
    assert n==j and slots==rec['slots']==meta['slots'][-1]
    assert qh.hexdigest()==rec['query_sha256'] and ch.hexdigest()==rec['list_sha256']
    assert np.all(r['diagnostic']<=1e-7)
    assert np.array_equal(r['reference'],r['rich'][:,3].astype(bool))
    assert np.array_equal(r['wide'],np.logical_or.reduce([r[m][:,3].astype(bool) for m in ['rich','plus','B','C','D']]))
    assert not np.any((~r['restricted'])&((r['narrow'][:,3]>0)|r['reference']))
    base=r['rich'];dev=read(root/(site+'_develop.json'))
    table=np.stack([r[k] for k in ('rich','plus','B','C','D')],axis=1)
    assert np.array_equal(table[:,dev['best']],r['best'])
    for m,k in enumerate(('direct','raw','unguarded','narrow','proxy')):
        p=r['info'][:,m];x=r['uncal'][:,m];y=r['corrected'][:,m]
        ix=0 if m<3 else m-2;w=r['chosen'][:,ix]
        assert set(w)<=set(range(5))
        b=np.zeros((4,3)) if m==1 else np.array(dev['bias'][('direct','narrow','proxy')[ix]])
        assert np.allclose(x+np.vstack([np.zeros(3),b])[w],y,rtol=0,atol=1e-13)
        select=(y@np.array([1.,.5,.05])>0)&(.5*y[:,1]+.05*y[:,2]>0)&((y[:,0]>0)|(m==2))
        assert np.array_equal(np.where(select,w,0),p)
        if m!=3:assert np.array_equal(table[np.arange(n),p],r[k])
        d=r[k]-base;changes=np.column_stack((d[:,0],d[:,0]*r['U'],d[:,3]*r['U']))
        assert np.allclose(changes,r['observed'][:,ix]*(p>0)[:,None],rtol=0,atol=1e-13)
        if m!=3:
            diff=table[np.arange(n),w]-base
            assert np.allclose(r['observed'][:,ix],np.column_stack((diff[:,0],diff[:,0]*r['U'],diff[:,3]*r['U'])),rtol=0,atol=1e-13)
    return dict(name=site,queries=n,slots=slots,blocks=len(blocks),max_violation=float(r['diagnostic'].max()),query_sha256=qh.hexdigest(),list_sha256=ch.hexdigest(),receipt_sha256=filehash(root/(site+'_test.json')))
if __name__=='__main__':
    assert __debug__ and not (root/'gate10.json').exists()
    lock=lock10.check();tic=time.perf_counter();t=stamp()
    receipts={s:audit(s,lock) for s in sites}
    assert lock==lock10.check()
    write(root/'gate10.json',dict(status='PASS',start=t,end=stamp(),seconds=time.perf_counter()-tic,sites=receipts,lock_sha256=lock,
        results={s:filehash(priv/(s+'.npz')) for s in sites}))
    print('GATE PASS',flush=True)
    stat10.run()
