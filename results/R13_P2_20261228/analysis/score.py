from core import *
def protected(ds):
    lock=read(pin(L/'readout_lock.json',(W/'lock.sha256').read_text().split()[0]))
    req(lock['status']=='P2_READOUT_LOCKED' and lock['registered_protocol']==proto and lock['fits']==48 and not lock['selection_uses_test'] and lock['core']==sha(W/'core.py') and lock['fit']==sha(W/'fit.py') and not lock['test_mounted'],'P2 release')
    pin(L/'preflight.json',lock['preflight'])
    coef={}
    for site in sites:
        a=read(pin(L/site/'fits.json',lock['entries'][site]))
        req(a['protocol']==proto and a['status']=='PASS' and len(a['rows'])==24,'fits')
        for r in a['rows']:
            c=read(pin(L/site/r['file'],r['sha256']))
            req(c['converged'] and np.isfinite(c['coefficients']).all(),'fit')
            if site==ds:coef[r['stage'],r['arm'],r['seed']]=np.array(c['coefficients'])
    return coef
def baselines(ds,q):
    lk=read(pin('/locked/release.json',bindings['R13_release']))
    req(lk['status']=='R13_BASELINE_TEST_RELEASED','R13')
    out={}
    for name in ['ppr','base3','dygformer']:
        key=ds+'/'+name;root=P('/tests')/key
        tr=read(pin(root/'receipt.json',bindings['R13_tests'][key]))
        req(tr['release_sha256']==bindings['R13_release'] and tr['status']=='LOCKED_TEST_COMPLETE' and tr['selected']==lk['entries'][key]['selected'] and tr['dataset']==ds and tr['method']==name and not tr['selection_uses_test'],'baseline receipt')
        names=[f'seed{j}_ranks.npz' for j in range(3)] if name=='dygformer' else ['deterministic_ranks.npz']
        req([x['path'] for x in tr['rank_files']]==names,'seed order')
        vs=[]
        for r,old in zip(tr['rank_files'],tr['test_results']):
            with np.load(pin(root/r['path'],r['sha256']),allow_pickle=False) as rec:
                req(np.array_equal(rec['event_index'],q),'baseline query')
                rank=rec['ranks']
            req(rank.shape==(len(q),2) and np.isfinite(rank).all() and (rank>=1).all() and (rank<=101).all() and np.array_equal(rank*2,np.round(rank*2)),'ranks')
            vs.append(1/rank)
            req(np.max(np.abs(vs[-1].mean(0)-old['metrics']['mrr']))<1e-10,'baseline MRR')
        out[name]=np.stack(vs if len(vs)==3 else vs*3)
    return out
def diagnostics(s,d,t,q,c,v,e,R):
    # Reconstruct the true replay boundaries without touching the neural model.
    tt=t[q];u=s[q];w=d[q];n=len(q)
    spans=[];batches=[];start=np.full(n,-1)
    for b,sl in enumerate(ranges(t,v,e,200)):
        lo,hi=sl.start,sl.stop
        left,right=np.searchsorted(q,[lo,hi])
        req(t[lo-1]<t[lo] and (hi==e or t[hi-1]<t[hi]),'batch group split')
        span=t[hi-1]-t[lo];spans.append(span)
        start[left:right]=lo
        batches.append((b,lo,hi,hi-lo,int(span),int(right-left)))
    req((start>=v).all(),'batch coverage')
    csvout(O/'batch.csv',[dict(zip(['batch','start_idx','end_exclusive','events','span_s','queries'],x)) for x in batches])
    stale=R[:,:,:,3]>=t[start,None,None]
    req(np.array_equal(stale[:,0,0],stale[:,1,0]),'stale')
    # All previously seen recipients, minus past/simultaneous and self.
    nn=int(max(s.max(),d.max()))+1
    srcorder=np.argsort(s,kind='stable');sid=np.r_[0,np.cumsum(np.bincount(s,minlength=nn))]
    first=np.full(nn,np.inf);np.minimum.at(first,d,t)
    avail=np.searchsorted(np.sort(first),tt,side='left')
    lower=np.searchsorted(t,tt,'left');upper=np.searchsorted(t,tt,'right')
    multi=np.zeros(n,bool);legal=np.zeros(n,int)
    enc=s.astype(np.int64)*nn+d
    distinct,ix=np.unique(enc,return_index=True)
    def reverse(ids,source,now):
        addr=ids.astype(np.int64)*nn+source
        pos=np.searchsorted(distinct,addr)
        ix2=pos.clip(max=len(ix)-1)
        return (distinct[ix2]==addr)&(t[ix[ix2]]<now)
    rev=reverse(w,u,tt)
    rn=np.empty_like(c,dtype=bool)
    for a in range(0,n,1500):
        b=min(n,a+1500)
        rn[a:b]=reverse(c[a:b],u[a:b,None,None],tt[a:b,None,None])
    for j,h in enumerate(u):
        idx=srcorder[sid[h]:sid[h+1]]
        i,k=np.searchsorted(idx,[lower[j],upper[j]])
        multi[j]=len(np.unique(d[idx[i:k]]))>1
        forbidden=np.unique(d[idx[:k]])
        legal[j]=avail[j]-np.count_nonzero(first[forbidden]<tt[j])-int(first[h]<tt[j])
    req((legal>=100).all(),'coverage')
    rrev=1/(1+np.sum(rn & (~rev[:,None,None]),axis=-1)+.5*np.sum(rn==rev[:,None,None],axis=-1))
    binid=np.searchsorted([1,4,15,63],R[:,0,0,0],side='left')
    blk=np.minimum(11,np.floor(12*(tt-t[v])/(t[e-1]-t[v]+1)).astype(int))
    a0=int(t[v]);period=int(t[e-1]-t[v])+1
    sizes=np.array([z[3] for z in batches])
    qs=[0,.25,.5,.75,.9,.95,.99,1.]
    diag=dict(queries=n,test_events=e-v,test_start_s=a0,test_duration_inclusive_s=period,source_clusters=len(np.unique(u)),recipient_clusters=len(np.unique(w)),
        batches=len(batches),quantiles=qs,batch_sizes=np.quantile(sizes,qs),batch_seconds=np.quantile(spans,qs),
        query_lag_seconds=np.quantile(tt-t[start],qs),prior_reverse_queries=int(sum(rev)),simultaneous_multiqueries=int(sum(multi)),positive_added=int(sum(stale[:,0,0])),
        negative_added=stale[:,:,1:].sum((0,2)),negative_slots_per_pool=n*100,negative_reverse=rn.sum((0,2)),below_512=int(sum(legal<512)),
        available_quantiles=np.quantile(legal,qs),n_all_warm_first=n,query_legality='verified')
    match=[]
    for p,pool in enumerate(pools):
        pos=R[:,p,0,0];neg=R[:,p,1:,0]
        dv=np.log1p(neg)-np.log1p(pos[:,None])
        for k,bn in enumerate(['1','2-4','5-15','16-63','64+','all']):
            m=(binid==k) if k<5 else np.ones(n,bool)
            def mean(z):return float(z[m].mean()) if m.any() else None
            def quant(z,x):return float(np.quantile(z[m],x)) if m.any() else None
            match.append(dict(pool=pool,count_group=bn,queries=int(m.sum()),sources=len(np.unique(u[m])),eligible_mean=mean(legal),eligible_min=int(legal[m].min()) if m.any() else None,eligible_median=quant(legal,.5),below_512=mean(legal<512),proposal_mean=mean(np.minimum(legal,512)) if p else None,coverage_selected=mean(100/legal),log_absolute_mean=mean(abs(dv)),log_absolute_median=quant(abs(dv),.5),log_absolute_p90=quant(abs(dv),.9),log_signed_mean=mean(dv),exact_slot=mean(dv==0),any_exact=mean((dv==0).any(1)),reverse_pos=mean(rev),multi=mean(multi),positive_added=mean(stale[:,0,0]),negative_added=mean(stale[:,p,1:])))
    csvout(O/'match.csv',match)
    return diag,dict(src=u,dst=w,block=blk,reverse=rev,multi=multi,added=stale[:,0,0],countbin=binid),rrev
def do(ds):
    coef=protected(ds)
    old=existing(ds)
    meta,s,d,t,q,c,n,v,e=load_data(ds,True)
    z=[getz(ds,j,q,'test') for j in range(3)]
    for j in range(3):
        claim=receipt(ds,f'seed{j}/test_claim.json')
        req(claim['dataset']==ds and claim['seed']==j and claim['release_sha256']==bindings['R10_release'],'test seed')
    ev=receipt(ds,'test_evaluation.json')
    h=manifest[ds+'/test_metrics_PRIVATE.npz']
    req(ev['metrics_sha256']==h and ev['release_sha256']==bindings['R10_release'] and ev['test_queries']==len(q) and not ev['fits_after_release'],'test receipt')
    with np.load(pin(A/ds/'test_metrics_PRIVATE.npz',h),allow_pickle=False) as f:
        req(np.array_equal(f['q'],q) and np.array_equal(f['src'],s[q]) and f['arms'].tolist()==origarms,'old query and seed order')
        m=f['metrics']
    req(m.shape==(3,11,len(q),2,6) and np.isfinite(m).all(),'metric shape')
    rr={a:m[:,k,:,:,0].copy() for k,a in enumerate(origarms)}
    names=['mrr','auc','nll','hits1','hits3','hits10']
    olderr=0
    for entry in rows(W/'ref/r10.csv'):
        if entry['dataset']==ds:
            vals=m[int(entry['seed']),origarms.index(entry['arm']),:,pools.index(entry['pool'])].mean(0)
            olderr=max(olderr,float(np.max(np.abs(vals-np.array([float(entry[k]) for k in names])))))
    req(olderr<1e-10,'published comparison')
    del m
    rr.update(baselines(ds,q))
    log('TEST_INPUTS_PASS',ds,len(q),olderr)
    X,R,r=history(s,d,t,q,c)
    log('FEATURES',ds,time.monotonic()-t0)
    diag,private,reverse=diagnostics(s,d,t,q,c,v,e,R)
    metrics=[]
    def metrics_for(ds,stage,name,j,rank,base):
        for p,pool in enumerate(pools):
            val=dict(site=ds,stage=stage,arm=name,seed=j,pool=pool,queries=len(q))
            metrics.append(dict(**val,mrr=base[:,p,0].mean(),hits1=(rank[:,p]<=1).mean(),hits3=(rank[:,p]<=3).mean(),hits10=(rank[:,p]<=10).mean(),auc=base[:,p,1].mean(),nll=base[:,p,2].mean()))
    # Binary reverse predictor reconstructed from its positive indicator and total ties/wins.
    # Rank contains the count of negative successes once the positive bit is known.
    pos=private['reverse'][:,None].astype(int)
    nr=np.rint(2*(1/reverse-1)-100*(1-pos)).astype(int)
    req(((nr>=0)&(nr<=100)).all(),'reverse counts')
    auc=(1+pos-nr/100)/2
    nll=np.log(np.exp(pos)+nr*np.e+100-nr)-pos
    metrics_for(ds,'reference','Reverse',-1,np.round(2/reverse)/2,np.stack([reverse,auc,nll],axis=-1))
    rr['Reverse']=np.stack([reverse]*3)
    log('DIAGNOSTIC',ds,time.monotonic()-t0)
    # Pre-release checks of scoring inputs are mandatory. Reconcile old outcomes before new scores.
    gaps={}
    for a in ['A','Recency','H_B','H_D','B','D']:
        for j in range(3):
            if a=='A':sc=z[j]
            elif a=='Recency':sc=r
            else:
                f=design(a,X,r,z[j])
                sc=np.einsum('qpkf,f->qpk',f.astype(np.float64),old[a,j],optimize=True)
                del f
            rk,mt=score(sc)
            gap=float(np.max(np.abs(mt[...,0]-rr[a][j])))
            gaps[a]=max(gaps.get(a,0),gap)
            req(gap==0,'old reciprocal rank mismatch '+a)
            del sc,mt,rk
    log('OLD_RECIPROCALS_EXACT',ds)
    for (stage,a,j),b in coef.items():
        f=design(a,X,r,None if j<0 else z[j])
        sc=np.einsum('qpkf,f->qpk',f.astype(np.float64,copy=False),b,optimize=True)
        del f
        rank,base=score(sc)
        req(np.isfinite(sc).all() and np.isfinite(base).all(),'score error')
        key=stage+'_'+a
        if key not in rr:rr[key]=np.empty((3,len(q),2))
        if j<0:rr[key][:]=base[...,0]
        else:rr[key][j]=base[...,0]
        metrics_for(ds,stage,a,j,rank,base)
        del sc,base,rank
    req(len(metrics)==50 and all(np.isfinite(a).all() and (a>0).all() and (a<=1).all() for a in rr.values()),'all scores')
    csvout(O/'metrics.csv',metrics)
    fn=O/'paired_PRIVATE.npz'
    np.savez(fn,**rr,**private)
    recheck()
    dump(O/'receipt.json',dict(dataset=ds,protocol=proto,lock=sha(L/'readout_lock.json'),tgn_inference=False,old_max_errors=gaps,published_max_error=olderr,verified_files=len(checked),scores_hash=sha(fn),metrics=sha(O/'metrics.csv'),matching=sha(O/'match.csv'),batches=sha(O/'batch.csv'),diagnostics=diag,runtime=runtime(),status='PASS'))
    log('SCORE_PASS',ds,runtime())
if __name__=='__main__':do(sys.argv[1].replace('score-',''))
