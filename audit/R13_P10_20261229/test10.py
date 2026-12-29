from decision import *
import sys,allocate
from scipy.optimize import linprog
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

methods='base full plain tree rich pool recent pop adapt fixed net plus B C D best raw unguarded narrow proxy direct'.split()
keys='u v t U reference wide restricted prior chosen info uncal corrected observed diagnostic'.split()
def load(site):
    mdl=models(site);r=read(root/(site+'_develop.json'))
    cal={k:np.array(v) for k,v in r['bias'].items()}
    with np.load(priv/(site+'_ridge.npz'),allow_pickle=False) as z:ridge=dict(z)
    return mdl,ridge,cal,r['best']
def forecast(X,state):
    mdl,ridge,cal,best=state
    p=propose(X,mdl)
    score=p['s'];U=p['U'];R=p['R']
    out={k:rr(sort(s)) for k,s in dict(base=p['base'],full=p['full'],plain=score['plain'],tree=score['tree'],pool=p['P'].mean(0),recent=-X[:,3],pop=X[:,0]).items()}
    out['rich']=rr(R)
    wide=[out['rich']]+[rr(o) for o in p['orders'][:4]]
    out.update(zip(['plus','B','C','D'],wide[1:]))
    out['best']=wide[best]
    raw=raw_prediction(p['F'],p['changed'],ridge)
    info=[];uncal=[];corrected=[]
    for name,k,bias in [('direct',0,cal['direct']),('raw',0,np.zeros((4,3))),('unguarded',0,cal['direct']),('narrow',4,cal['narrow']),('proxy',0,cal['proxy'])]:
        y=p['proxy'] if name=='proxy' else raw[k:k+4]
        j,a,z,h=apply(y,p['changed'][k:k+4],bias,guard=name!='unguarded')
        info.append(a);uncal.append(z);corrected.append(h)
        out[name]=wide[a] if not k or a==0 else rr(p['orders'][a+3])
    old=p['old'];ids=old[p['cov'][3][old]]
    diag=[]
    for name,mode in [('adapt','adapt'),('fixed','fixed')]:
        out[name],d=allocate.solve(old,score['rich'],U,ids,mode)
        diag.extend(d[k] for k in ('residual','abs_gap','request_gap'))
    bundle=net.setup(old,score['rich'],U,ids,p['P'],out['adapt'])
    out['net'],d=technical(bundle,out['adapt'],'net')
    diag.extend(d[k] for k in ('residual','abs_gap','request_gap'))
    assert set(out)==set(methods)
    total=wide[0].sum(axis=0)
    for k in ('adapt','fixed','net'):
        assert np.max(abs(out[k].sum(axis=0)-total))<=1e-7 and np.isfinite(out[k]).all()
    assert max(diag)<=1e-7
    assert np.array_equal(out['rich'][:,3].astype(bool),p['cov'][0])
    return p,out,info,uncal,corrected,diag
def score(X,state):
    start=time.process_time()
    p,out,info,uncal,corrected,diag=forecast(X,state)
    win=[]
    raw=raw_prediction(p['F'],p['changed'],state[1])
    for pred,ch in [(raw[:4],p['changed'][:4]),(raw[4:],p['changed'][4:]),(p['proxy'],p['changed'][:4])]:
        win.append(int(choose(pred,ch))+1)
    return p,out,info,uncal,corrected,diag,win,time.process_time()-start
def execution(site):
    import lock10
    assert __debug__ and site in sites
    path=priv/(site+'.npz')
    assert not path.exists() and not (root/(site+'_test.json')).exists()
    r=dict(start=stamp(),lock=lock10.check(),site=site)
    tic=time.perf_counter();ct=time.process_time()
    stage=priv/(site+'_blocks');stage.mkdir(exist_ok=True)
    prev=sorted(stage.glob('*.npz'));mem=[];buf=defaultdict(list)
    state=load(site)
    tot=0;cpu=0.;hashes=[]
    def flush():
        nonlocal buf
        if not buf:return
        f=stage/('%06d.npz'%tot)
        from io import BytesIO
        dest=BytesIO();np.savez(dest,**buf)
        with f.open('xb') as fh:fh.write(dest.getvalue())
        hashes.append(filehash(f));mem.append({k:np.asarray(v) for k,v in buf.items()});buf=defaultdict(list)
        print('CHECKPOINT',site,tot,len(hashes),round(time.perf_counter()-tic,3),stamp(),flush=True)
    skip=0
    for file in prev:
        with np.load(file,allow_pickle=False) as z:mem.append(dict(z))
        hashes.append(filehash(file));skip+=len(mem[-1]['u']);assert skip==int(file.stem)
    if prev:r.update(preserved=skip,initial_blocks=list(hashes))
    for i,(S,t,u,ids,labels) in enumerate(stream(site,'test',r),1):
        if tot<skip:
            tot+=len(labels);assert tot<=skip
            continue
        X=S.features(ids,t,u)
        p,out,info,uncal,corrected,diag,win,sec=score(X,state)
        cpu+=sec
        loc=np.array([np.flatnonzero(ids==v).item() for v in labels])
        y,Q,B=targets(p,loc)
        for j,(v,e) in enumerate(zip(labels,loc)):
            tot+=1
            buf['u'].append(u);buf['v'].append(v);buf['t'].append(t);buf['U'].append(p['U'][e])
            for k,c in zip(('reference','wide','restricted','prior'),p['cov']):buf[k].append(c[e])
            for k in methods:buf[k].append(out[k][e].copy())
            obs=np.array([y[j,w-1+off] if w else np.zeros(3) for w,off in zip(win,[0,4,0])])
            for k,val in [('chosen',win),('info',info),('uncal',uncal),('corrected',corrected),('observed',obs),('diagnostic',diag)]:buf[k].append(val)
        if i%125==0:flush()
    flush()
    assert tot==r['queries'] and set(mem[0])==set(keys+methods)
    assert lock10.check()==r['lock']
    with path.open('xb') as h:np.savez(h,**{k:np.concatenate([z[k] for z in mem]) for k in mem[0]})
    r.update(end=stamp(),seconds=time.perf_counter()-tic,cpu_seconds=time.process_time()-ct,prediction_cpu=cpu,sha256=filehash(path),blocks=hashes)
    write(root/(site+'_test.json'),r);print('COMPLETE',site,r['end'],r['seconds'])
if __name__=='__main__':execution(sys.argv[1])
