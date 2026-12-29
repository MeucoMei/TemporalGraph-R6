"""Technical recovery only. Keep original solver first. Exact variable relabeling on solver failure."""
from history import *
import sys,net,test9,lock9
from scipy.optimize import linprog
from pathlib import Path
def technical(*args,**kwargs):
    try:return original(*args,**kwargs)
    except ArithmeticError:pass
    for j in range(16):
        def retry(c,**kw):
            order=np.random.default_rng(170901+j).permutation(len(c))
            for k in ('A_ub','A_eq'):kw[k]=kw[k][:,order]
            kw['bounds']=kw['bounds'][order]
            kw['options']['presolve']=j%2==0
            if j>=6:kw['options']['simplex_dual_edge_weight_strategy']='dantzig' if j%3 else 'devex'
            result=linprog(c[order],**kw)
            if result.success:result.x=result.x[np.argsort(order)]
            return result
        net.linprog=retry
        try:
            z=net._decision(*args,**kwargs)
            print('EXACT_REINDEX_PASS',args[2],j,flush=True)
            return z
        except ArithmeticError as err:print('RETRY_FAILED',args[2],j,str(err),flush=True)
        finally:net.linprog=linprog
    raise ArithmeticError("reindex exhausted")
original=net.decision
def init(site,bind):
    assert lock9.check()==bind['lock'] and filehash(Path(__file__))==bind['code']
    net.decision=technical
    test9.init_worker(site)
def run(site,nworker):
    import concurrent.futures as cf
    from collections import deque
    assert not sys.flags.optimize and site in sites
    path=priv/(site+'.npz')
    assert not path.exists() and not (root/(site+'_test.json')).exists()
    checkpoint=priv/(site+'_partial')
    blocks=sorted(checkpoint.glob('*.npz'))
    r=dict(start=stamp(),lock=lock9.check(),workers=nworker);start=time.perf_counter();cpu=time.process_time()
    bind=dict(lock=r['lock'],code=filehash(Path(__file__)),time=r['start'],blocks={f.name:filehash(f) for f in blocks})
    receipt=root/(site+'_resume_'+str(len(blocks))+'.json')
    write(receipt,bind)
    r['recovery']=filehash(receipt)
    print('VERIFY',site,r,flush=True)
    rows=defaultdict(list);diag=defaultdict(list);m=0;work=0.
    for f in blocks:
        assert int(f.stem)==m+100
        with np.load(f,allow_pickle=False) as chunk:
            for k in chunk.files:
                assert len(chunk[k])==100
                if k.startswith('audit_'):diag[k[6:]].extend(chunk[k])
                else:rows[k].extend(chunk[k])
        m+=100
    print('PRESERVED',m,flush=True)
    last=m;skip=m;pending=deque()
    r['preserved_queries']=m
    def flush():
        nonlocal last
        if last==m:return
        with (checkpoint/('%06d.npz'%m)).open('xb') as h:
            np.savez(h,**{k:x[last:m] for k,x in rows.items()},**{'audit_'+k:x[last:m] for k,x in diag.items()})
        last=m
    def consume():
        nonlocal work,m
        fut,ids,t,u,labels,rev=pending.popleft()
        (res,extra,d),elapsed=fut.result()
        work+=elapsed
        assert len(labels)==1
        for v in labels:
            y,=np.flatnonzero(ids==v)
            for k,z in dict(t=t,u=u,v=v,U=bool(rev[y]==0)).items():rows[k].append(z)
            for k,z in res.items():rows[k].append(z[y].copy())
            for k,z in extra.items():rows[k].append(z[y] if isinstance(z,np.ndarray) else z)
            for k,z in d.items():diag[k].append(z)
        m+=1
        if m%100==0:flush();print(site,m,'queries',round(time.perf_counter()-start,3),'s',stamp(),flush=True)
    with cf.ProcessPoolExecutor(nworker,initializer=init,initargs=(site,bind)) as pool:
        for i,(S,t,u,ids,labels) in enumerate(stream(site,'test',r)):
            if i<skip:
                assert (rows['t'][i],rows['u'][i],rows['v'][i])==(t,u,labels[0])
                continue
            X=S.features(ids,t,u)
            pending.append((pool.submit(test9.process,X),ids,t,u,labels,X[:,8].copy()))
            if len(pending)>=nworker+2:consume()
        while pending:consume()
    flush()
    r['worker_compute_seconds']=work
    assert r['lock']==lock9.check() and all(len(x)==r['queries'] for x in rows.values())
    assert all(len(x)==m for x in diag.values()) and filehash(Path(__file__))==bind['code']
    np.savez(path,**rows)
    r.update(rows_sha256=filehash(path),end=stamp(),seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
        audit={k:dict(mean=float(np.mean(a)),min=float(min(a)),max=float(max(a)),sum=float(np.sum(a)),positive=int(np.count_nonzero(np.array(a)>1e-7))) for k,a in diag.items()})
    write(root/(site+'_test.json'),r)
    print('SEALED',site,r['seconds'],r['end'],r['rows_sha256'],flush=True)
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]))
