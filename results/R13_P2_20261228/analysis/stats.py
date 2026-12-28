"""Rebuild archived uncertainty first. P2 alone uses its own 24-row Holm family."""
from core import *
import cluster_replay as cr
def holm(t):
    h=0.
    for i,r in enumerate(sorted(t,key=lambda r:r['p_source'])):
        h=max(h,min(1.,r['p_source']*(len(t)-i)))
        r['p_holm']=h
        r['passed']=bool(r['theta']>=(0 if r['pool']=='ordinary' else .005) and min(r['seed_effects'])>0 and min(r['source_ci'][0],r['cross_ci'][0])>0 and h<.05)
def grouped(delta,ids):
    _,idx=np.unique(ids,return_inverse=True)
    return np.bincount(idx),np.stack([np.bincount(idx,weights=v) for v in delta])
def interval(z):return np.quantile(z,[.025,.975]).tolist()
def bind():
    data={}
    lock=(W/'lock.sha256').read_text().split()[0]
    for ds in sites:
        p=P('/data')/ds
        a=read(p/'receipt.json')
        req(a['dataset']==ds and a['protocol']==proto and a['lock']==lock and a['status']=='PASS','score linkage')
        with np.load(pin(p/'paired_PRIVATE.npz',a['scores_hash']),allow_pickle=False) as f:
            data[ds]={k:f[k] for k in f.files}
    return data
def replay(data):
    req(sha(W/'cluster_replay.py')=='e82a45ca5b062699b8cb9345b0b6fdd14eed19bd5ee3391ff4dc2a2ed4b990b9','P01 independent checker')
    verify=[]
    fn=pin('/compare.py','b032228609bf9db6fe9fa1a949390287f11e5cfe90e9e1501988f277656c486b')
    f13,=loadfn(P(fn),['bootstrap'])
    f10,=loadfn(S/'source/analyze.py',['bootstrap'])
    for family,filename,num in [('R10','contrasts.csv',20),('R13C','paired.csv',12)]:
        rr=rows(W/'ref'/filename);summ={};result=[]
        req(len(rr)==num,'family')
        rng=np.random.default_rng(9831)
        for i,r in enumerate(rr):
            ds=r['dataset'];p=pools.index(r['pool']);d=data[ds]
            a,b=r['contrast'].split('-') if family=='R10' else ('D',r['baseline'])
            x,y=d[a][:,:,p],d[b][:,:,p]
            e=x-(.98 if not p else 1)*y
            src=d['src']
            summ['n'+str(i)],summ['s'+str(i)]=grouped(e,src)
            if family=='R10':sc,cc,pv,G=f10(e,src,rng)
            else:
                t=f13(e,src)
                sc,cc,pv,G=[t[k] for k in ('source_ci','cross_ci','p_source','clusters')]
                sc,cc=np.asarray(sc),np.asarray(cc)
            z=dict(family=family,dataset=ds,pair=a+'-'+b,pool=r['pool'],theta=float(e.mean()),raw_mrr_diff=float((x-y).mean()),seed_effects=e.mean(1).tolist(),source_ci=sc.tolist(),cross_ci=cc.tolist(),p_source=float(pv),n_clusters=G)
            result.append(z)
        holm(result)
        for r,z in zip(rr,result):
            diffs=[]
            for k in ['theta','raw_mrr_diff','seed_effects','source_ci','cross_ci','p_source','p_holm']:
                val=json.loads(r['effect' if k=='theta' else k])
                diffs.append(float(np.max(abs(np.asarray(val)-z[k]))))
            z['max_error']=max(diffs)
            req(z['max_error']<1e-10 and z['passed']==(r['pass']=='True'),'legacy numeric parity')
        fp=O/(family+'_cluster_PRIVATE.npz')
        np.savez(fp,**summ)
        cr.compare(family,fp)
        verify+=result
        log('ORIGINAL_AND_CLUSTER_REPLAY_VERIFIED',family,max(v['max_error'] for v in result))
    dump(O/'legacy.json',verify)
    csvout(O/'legacy.csv',verify)
    return dict(rows=len(verify),max_error=max(z['max_error'] for z in verify),cluster_files_sha256={a:sha(O/(a+'_cluster_PRIVATE.npz')) for a in ['R10','R13C']})
pairs=['DR-H_DR','DR-BR','BR-H_BR','DR-D','D-Recency','DR-Recency','D-B','D-H_D','H_DR-H_D','C','C_R']
def extract(d,p,stage):
    a={k:v[:,:,p] for k,v in d.items() if v.ndim==3}
    for k in latearms:
        if stage+'_'+k in a:a[k]=a[stage+'_'+k]
    changes=[a[x]-a[y] for x,y in [n.split('-') for n in pairs[:9]]]+[(a['B']-a['H_B'])-(a['D']-a['H_D']),(a['BR']-a['H_BR'])-(a['DR']-a['H_DR'])]
    return a,np.stack(changes)
def vectorboot(arr,ids,allblocks=False):
    # arr shape contrasts,seed,query. Index replication counts equivalent to direct indexing.
    rng=np.random.default_rng(9831)
    k=arr.shape[0]
    idx=ids if allblocks else np.unique(ids,return_inverse=True)[1]
    n=np.bincount(idx,minlength=12 if allblocks else 0);g=len(n)
    mat=np.stack([np.bincount(idx,weights=v,minlength=g) for v in arr.reshape(-1,arr.shape[-1])],axis=1)
    bo=[];co=[]
    for off in range(0,2000,32):
        b=min(32,2000-off)
        sel=rng.integers(0,g,size=(b,g))
        nc=np.bincount((sel+np.arange(b)[:,None]*g).ravel(),minlength=b*g).reshape(b,g).astype(float)
        den=nc@n
        req((den>0).all(),'empty resampled denominator')
        val=((nc@mat)/den[:,None]).reshape(b,k,3)
        seed=rng.integers(0,3,(b,3))
        bo.append(val.mean(2));co.append(np.take_along_axis(val,seed[:,None,:],axis=2).mean(2))
    return np.vstack(bo),np.vstack(co)
def derived(ds,d,p,stage,x):
    bv,cv=vectorboot(x,d['src'])
    dv,_=vectorboot(x,d['dst'])
    tv,_=vectorboot(x,d['block'],True)
    effect=x.mean(axis=(1,2))
    ret=[]
    for i,name in enumerate(pairs):
        avg=effect[i]
        seeds=x[i].mean(1)
        qq=abs(bv[:,i]-avg)>=abs(avg)
        ret.append(dict(dataset=ds,pool=pools[p],stage=stage,pair=name,raw_mean=avg,seed_raw=seeds.tolist(),leave_seed_out=((seeds.sum()-seeds)/2).tolist(),source_ci=interval(bv[:,i]),cross_ci=interval(cv[:,i]),recipient_ci=interval(dv[:,i]),time_ci=interval(tv[:,i]),centered_source_tail=(1+int(qq.sum()))/2001))
    return ret
def run(data):
    tests=[];checks=[];strata=[];leave=[];summ={}
    for ds,d in data.items():
        log('SENSITIVITY',ds)
        strata_masks=[('all','all',np.ones(len(d['src']),bool))]
        for key in ['reverse','added','multi']:
            strata_masks+=[(key,'yes',d[key]),(key,'no',~d[key])]
        strata_masks+=[('count',name,d['countbin']==i) for i,name in enumerate(['1','2-4','5-15','16-63','64+'])]
        strata_masks+=[('block',str(i+1),d['block']==i) for i in range(12)]
        for p,pool in enumerate(pools):
            a,x=extract(d,p,'early')
            b,y=extract(d,p,'late')
            for i,name in enumerate(pairs[:6]):
                arm,control=name.split('-')
                theta=a[arm]-(.98 if p==0 else 1.)*a[control]
                num=len(tests)
                n,ss=grouped(theta,d['src'])
                summ['n'+str(num)],summ['s'+str(num)]=n,ss
                ci,cross,pv=cr.bootstrap(ss,n,np.random.default_rng(9831),32)
                tests.append(dict(dataset=ds,pool=pool,pair=name,n_queries=len(d['src']),n_sources=len(n),raw_mean=float(x[i].mean()),theta=float(theta.mean()),seed_effects=theta.mean(1).tolist(),source_ci=ci.tolist(),cross_ci=cross.tolist(),p_source=float(pv)))
            for stage,arr in [('early',x),('late',y),('late_minus_early',y-x)]:
                checks.extend(derived(ds,d,p,stage,arr))
                av=arr.mean(1)
                for k,g,mask in strata_masks:
                    if stage=='late_minus_early' and k not in ['block','all']:continue
                    row=dict(dataset=ds,pool=pool,stage=stage,stratum=k,group=g,queries=int(sum(mask)),sources=len(np.unique(d['src'][mask])),recipients=len(np.unique(d['dst'][mask])))
                    if stage!='late_minus_early':
                        z=a if stage=='early' else b
                        for method in ['A','B','D','H_B','H_D','BR','DR','H_BR','H_DR','Recency','Reverse','ppr','base3','dygformer']:
                            row[method]=float(z[method][:,mask].mean()) if mask.any() else None
                    else:
                        for method in ['A','B','D','H_B','H_D','BR','DR','H_BR','H_DR','Recency','Reverse','ppr','base3','dygformer']:row[method]=None
                    row.update({name:float(av[i,mask].mean()) if mask.any() else None for i,name in enumerate(pairs)})
                    strata.append(row)
                    if k=='block':
                        leave.append(dict(dataset=ds,pool=pool,stage=stage,omit=int(g),excluded=int(mask.sum()),retained=int((~mask).sum()),**{name:float(av[i,~mask].mean()) for i,name in enumerate(pairs)}))
    holm(tests)
    req(len(tests)==24 and len(checks)==132 and len(leave)==144,'incomplete')
    for t in tests:
        chk=next(r for r in checks if (r['dataset'],r['pool'],r['stage'],r['pair'])==(t['dataset'],t['pool'],'early',t['pair']))
        req(abs(t['raw_mean']-chk['raw_mean'])<1e-11,'raw consistency')
        if t['pool']=='difficult':
            for k in ['source_ci','cross_ci']:req(np.max(abs(np.array(chk[k])-t[k]))<1e-10,'vector bootstrap')
    for z in checks:
        vs=[r[z['pair']] for r in leave if (r['dataset'],r['pool'],r['stage'])==(z['dataset'],z['pool'],z['stage'])]
        z.update(omit_min=min(vs),omit_max=max(vs))
    np.savez(O/'P2_cluster_PRIVATE.npz',**summ)
    for name,table in [('screen',tests),('sensitivity',checks),('strata',strata),('leave_block',leave)]:csvout(O/(name+'.csv'),table)
    dump(O/'screen.json',tests)
    return dict(registered=24,met=int(sum(r['passed'] for r in tests)),strata=len(strata),sensitivity=len(checks),leave_block=len(leave),cluster_sha256=sha(O/'P2_cluster_PRIVATE.npz'))
if __name__=='__main__':
    req(__debug__,'needs assertions')
    data=bind()
    legacy=replay(data)
    log('LEGACY_REPLAY_OK')
    result=run(data)
    recheck()
    dump(O/'completion.json',dict(protocol=proto,lock=(W/'lock.sha256').read_text().split()[0],legacy=legacy,p2=result,runtime=runtime(),independent_confirmation=False,original_R13='BLOCKED',original_R9D2='NOT_SUPPORTED',files={x.name:sha(x) for x in O.iterdir() if not x.name.endswith('.npz')}))
    log('COMPLETE',result['met'],runtime())
