from core import *
gate=L/'preflight.json'
def verify():
    g=read(gate)
    req(g['status']=='PASS' and g['protocol']==proto and g['core']==sha(W/'core.py') and g['fit']==sha(W/'fit.py'),'preflight')
def models():
    for lab,arms in [('early',newarms),('late',latearms)]:
        for a in arms:
            for j in ([-1] if a.startswith('H_') else range(3)):
                yield lab,a,j
def check():
    req(score(np.array([1.,1.,2.,0.]))[0]==2.5,'tie')
    for test in (histfit,fitread):
        _,a=test(np.random.default_rng(123).normal(size=(100,101,9)))
        req(a['converged'],'synthetic')
    req([(x.start,x.stop) for x in ranges(np.array([0.,1.,1.,2.]),0,4,2)]==[(0,3),(3,4)],'tie groups')
    for ds in sites:
        meta,s,d,t,q,c,n,v,e=load_data(ds)
        existing(ds)
        for j in range(3):
            z=getz(ds,j,q,'validation')
            fr=receipt(ds,f'seed{j}/fit_receipt.json')
            req(fr['status']=='FIT_AND_VALIDATION_COMPLETE' and fr['identity']['config']['training_negatives']==8 and fr['identity']['method']=='fixed_50pct','train')
            old=receipt(ds,f'readouts/seed{j}.json')
            req(old['cutoff']==t[q[len(q)//2]] and old['early_queries']==meta['early_val'],'split')
        log('PREFLIGHT_PASS',ds,len(q),3,'exact validation rankings, pre-test mounts only')
    recheck()
    dump(O/'preflight.json',dict(status='PASS',protocol=proto,datasets=sites,checked=len(checked),runtime=runtime(),validation_ranks_exact=6,inputs='dev_only',test_mounted=False,synthetic=True,core=sha(W/'core.py'),fit=sha(W/'fit.py'),registration=sha(W/'registration')))
def fit(ds):
    verify()
    meta,s,d,t,q,c,n,v,e=load_data(ds)
    existing(ds)
    zs=[getz(ds,j,q,'validation') for j in range(3)]
    log('VALIDATION',ds,len(q))
    X,R,rec=history(s,d,t,q,c)
    early=t[q]<t[q[len(q)//2]]
    req(int(sum(early))==meta['early_val'] and int(sum(~early))==meta['late_val'],'mask')
    log('CANDIDATES_FEATURES_OK',ds,time.monotonic()-t0)
    reports=[]
    for part,a,j in models():
        keep=early if part=='early' else ~early
        start=time.monotonic()
        F=design(a,X[keep,0],rec[keep,0],None if j<0 else zs[j][keep,0])
        b,fr=(histfit if j<0 else fitread)(F)
        req(fr['converged'] and np.isfinite(b).all() and np.isfinite(fr['objective']) and (j<0 or b[0]>0),'optimizer '+str(fr.get('message')))
        fn=part+'_'+a+'_'+str(j)+'.json'
        dump(O/fn,fr)
        reports.append(dict(site=ds,stage=part,arm=a,seed=j,queries=len(F),features=len(b),iterations=fr['iterations'],objective=fr['objective'],seconds=time.monotonic()-start,converged=fr['converged'],file=fn,sha256=sha(O/fn)))
        log('FIT',ds,len(reports),part,a,j,'OK',round(time.monotonic()-start,3))
        del F
    req(len(reports)==24,'count')
    recheck()
    dump(O/'fits.json',dict(status='PASS',site=ds,protocol=proto,gate=sha(gate),validation_candidates=meta['files']['dev/candidates.npz'],validation_query_order=datahash(q),cutoff=t[q[len(q)//2]],rows=reports,timing=runtime(),test_mounted=False))
def lock():
    verify()
    ent={}
    for ds in sites:
        x=read(L/ds/'fits.json')
        req(x['site']==ds and x['status']=='PASS' and x['gate']==sha(gate) and x['protocol']==proto and not x['test_mounted'],'site')
        req({(r['stage'],r['arm'],r['seed']) for r in x['rows']}==set(models()) and len(x['rows'])==24,'coverage')
        for r in x['rows']:
            f=read(pin(L/ds/r['file'],r['sha256']))
            req(f['converged'] and np.isfinite(f['coefficients']).all(),'nonfinite')
        ent[ds]=sha(L/ds/'fits.json')
    dump(O/'readout_lock.json',dict(status='P2_READOUT_LOCKED',registered_protocol=proto,preflight=sha(gate),original_release=bindings['R10_release'],fits=48,entries=ent,selection_uses_test=False,post_hoc=True,test_mounted=False,utc=now(),core=sha(W/'core.py'),fit=sha(W/'fit.py')))
    log('LOCKED',sha(O/'readout_lock.json'))
if __name__=='__main__':
    req(not list(A.rglob('test*')) and not list(I.rglob('sealed_test')),'isolation')
    cmd=sys.argv[1]
    if cmd=='preflight':check()
    elif cmd in sites:fit(cmd)
    elif cmd=='lock':lock()
    else:raise ValueError('stage')
