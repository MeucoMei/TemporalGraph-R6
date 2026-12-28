"""Audit primary screen with two summation orders and joint dependence sensitivity."""
from read_ext import *
pin(W/'stats.py','500d3f8d0b023d651ff73527860101e6712df5503889f24c4eaf61e025f63135')
import stats as p2stats
boot,adj=loadfn(pin(P('/compare.py'),'b032228609bf9db6fe9fa1a949390287f11e5cfe90e9e1501988f277656c486b'),['bootstrap','holm'])
pairs=['DRV-H_DRV','DRV-BRV','BRV-H_BRV','DRV-DR','DR-H_DR','DR-BR','attenuation']
def raw(d,stage):
    arr={k[len(stage)+1:]:v.transpose(2,0,1) for k,v in d.items() if k.startswith(stage+'_')}
    diffs=[arr[a]-arr[b] for a,b in (k.split('-') for k in pairs[:-1])]
    return np.stack(diffs+[diffs[4]-diffs[0]],axis=1)
def ci(x):return np.quantile(x,[.025,.975],axis=0)
def product(x,d):
    # x is [period, pool, contrast, seed, query]. Joint common draws, no refitting.
    indices=[np.unique(d[k],return_inverse=True)[1] for k in ('src','dst','block')]
    ns,nd,nb=[int(k.max())+1 for k in indices]
    rng=np.random.default_rng(13003);a=x.reshape(-1,len(d['src'])).T.copy(order='C')
    sims=[];denominators=[]
    for start in range(0,2000,16):
        k=min(16,2000-start)
        w=np.ones((k,a.shape[0]))
        for ix,n in zip(indices,[ns,nd,nb]):w*=rng.exponential(size=(k,n))[:,ix]
        z=rng.exponential(size=(k,3));z/=z.sum(1,keepdims=True)
        den=w.sum(1);denominators.append(den)
        scores=((w@a)/den[:,None]).reshape(k,*x.shape[:-1])
        vals=(scores*z[:,None,None,None,:]).sum(-1)
        if start==0:
            explicit=np.sum(x*w[0]*z[0,:,None],axis=(-1,-2))/den[0]
            req(np.max(abs(vals[0]-explicit))<1e-11,'joint product')
        sims.append(vals)
    sims=np.concatenate(sims)
    obs=x.mean(axis=(-1,-2))
    req(sims.shape==(2000,3,2,7) and np.isfinite(sims).all() and np.min(denominators)>0,'product weights')
    sd=sims[:,0].std(axis=0,ddof=1)
    active=sd>1e-15
    z=(sims[:,0]-obs[0])/np.where(active,sd,1)
    q95=float(np.quantile(np.max(np.abs(z)*active,axis=(1,2)),.95))
    return ci(sims),sd,q95,active,dict(sources=ns,recipients=nd,nonempty_blocks=nb,q95=q95,minimum_denominator=float(np.min(denominators)),draws=2000,seed=13003)
def append_csv(name,data):
    csvout(O/(name+'.csv'),[{k:(json.dumps(v,separators=(',',':'),allow_nan=False) if isinstance(v,(list,tuple)) else v) for k,v in r.items()} for r in data])
def main(family):
    checks=[];sensitivity=[];strata=[];jack=[];summaries=[];errors=[];audit={}
    lock=read('/lock.json');req(lock['family']==family and lock['status']=='P3_LOCKED' and lock['protocol']==protocol and lock['code']==code(),'validation lock')
    for ds in groups[family]:
        root=P('/data')/ds
        rec=read(root/'receipt.json')
        req(rec['protocol']==protocol and rec['dataset']==ds and rec['lock']==sha(P('/lock.json')) and rec['status']=='PASS','score')
        with np.load(pin(root/'paired_PRIVATE.npz',rec['paired']),allow_pickle=False) as z:d={k:z[k] for k in z.files}
        req(datahash(d['q'])==rec['query_hash'] and np.all(np.diff(d['q'])>0),'query order')
        ms=rows(pin(root/'metrics.csv',rec['metrics']))
        req(len(ms)==74,'metrics')
        for stage,a,pool in sorted(set((r['stage'],r['arm'],r['pool']) for r in ms)):
            vals=[r for r in ms if (r['stage'],r['arm'],r['pool'])==(stage,a,pool)]
            ids=[int(r['seed']) for r in vals]
            req(ids==([-1] if a.startswith('H_') or a in ['Reverse','Recency'] else [0,1,2]),'arm seed order')
            key=a if stage=='reference' else stage+'_'+a
            qmean=d[key][:,:,pools.index(pool)].mean(1)
            req(np.max(np.abs(qmean-np.array([float(t['mrr']) for t in vals])))<1e-11,'metric identity')
            z=dict(dataset=ds,stage=stage,arm=a,pool=pool,queries=len(d['q']),independent_fits=len(ids) if a not in ['Reverse','Recency'] else 0)
            for k in ('mrr','hits1','hits3','hits10','auc','nll'):
                b=np.array([float(r[k]) for r in vals])
                z[k]=float(b.mean());z[k+'_sd']=float(b.std(ddof=1)) if len(ids)>1 else None
            summaries.append(z)
        x0,x1=raw(d,'early'),raw(d,'late')
        x=np.stack([x0,x1,x1-x0])
        theta=[]
        for p,pool in enumerate(pools):
            for pair in pairs[:4]:
                a,b=pair.split('-');theta.append(d['early_'+a][:,:,p]-(1 if p else .98)*d['early_'+b][:,:,p])
        theta=np.stack(theta)
        # Original resampling function plus an independent multiplicity-matrix implementation.
        bb,bc=p2stats.vectorboot(theta,d['src'])
        for i,U in enumerate(theta):
            out=boot(U,d['src'])
            s,c=ci(bb[:,i]),ci(bc[:,i])
            p,k=divmod(i,4)
            seed=U.mean(1);point=U.mean()
            tails=min(1.,2*(1+min(int(sum(bb[:,i]<=0)),int(sum(bb[:,i]>=0))))/2001)
            err=max(np.max(abs(s-out['source_ci'])),np.max(abs(c-out['cross_ci'])),abs(tails-out['p_source']))
            req(err<1e-10,'sum verification');errors.append(float(err))
            checks.append(dict(dataset=ds,pool=pools[p],pair=pairs[k],raw=float(x0[p,k].mean()),theta=float(point),seed_effects=seed.tolist(),source_ci=out['source_ci'],cross_ci=out['cross_ci'],p_source=out['p_source'],p_centered=(1+int(sum(abs(bb[:,i]-point)>=abs(point))))/2001,n_clusters=out['clusters'],replay_max_error=float(err)))
        log('SCREEN_REPLAY_PASS',ds,max(errors))
        joint,sd,q95,active,info=product(x,d)
        audit[ds]=dict(**info,scores=sha(root/'receipt.json'),queries=len(d['q']),reverse=int(d['reverse'].sum()))
        src,cross=p2stats.vectorboot(x.reshape(-1,3,len(d['q'])),d['src'])
        for l,st in enumerate(['early','late','late_minus_early']):
            for p,pool in enumerate(pools):
                for k,pair in enumerate(pairs):
                    key=dict(dataset=ds,stage=st,pool=pool,pair=pair)
                    i=l*14+p*7+k
                    w=x[l,p,k];mean=w.mean();byseed=w.mean(1);byq=w.mean(0)
                    req(np.isclose(byq.mean(),mean),'mean')
                    lo=hi=None
                    if l==0 and active[p,k]:lo,hi=mean-q95*sd[p,k],mean+q95*sd[p,k]
                    loo=[]
                    for b in range(12):
                        mask=d['block']==b
                        z=float(byq[~mask].mean()) if (~mask).any() else None
                        loo.append(z)
                        jack.append(dict(**key,block=b,count=int(mask.sum()),block_mean=float(byq[mask].mean()) if mask.any() else None,omit_block=z))
                    keep=[z for z in loo if z is not None]
                    sensitivity.append(dict(**key,raw=float(mean),seeds=byseed.tolist(),source_ci=ci(src[:,i]).tolist(),cross_ci=ci(cross[:,i]).tolist(),joint_ci=joint[:,l,p,k].tolist(),sim_lower=lo,sim_upper=hi,degenerate=bool(not active[p,k]) if l==0 else None,omit_seed=((byseed.sum()-byseed)/2).tolist(),omit_block_min=min(keep) if keep else None,omit_block_max=max(keep) if keep else None))
                    for has in [False,True]:
                        mask=d['reverse']==has;num=int(mask.sum())
                        contrib=float(byq[mask].sum()/len(byq))
                        strata.append(dict(**key,prior_reverse=has,count=num,mean=float(byq[mask].mean()) if num else None,weighted_contribution=contrib,signed_share=contrib/mean if abs(mean)>1e-15 else None))
                    req(abs(sum(z['weighted_contribution'] for z in strata[-2:])-mean)<1e-12,'strata')
        log('JOINT_COMPLETE',ds,info)
    p2stats.holm(checks)
    for z,h,c in zip(checks,adj([r['p_source'] for r in checks]),adj([r['p_centered'] for r in checks])):
        req(abs(z['p_holm']-h)<1e-12,'Holm')
        z['centered_holm']=float(c)
        z['point_threshold']=0.005 if z['pool']=='difficult' else 0.
        z['failures']=[key for key,ok in [('point',z['theta']>=z['point_threshold']),('seed',min(z['seed_effects'])>0),('source',z['source_ci'][0]>0),('crossed',z['cross_ci'][0]>0),('tail',z['p_holm']<.05)] if not ok]
        req(z['passed']==(not z['failures']),'decision')
    req(len(checks)==len(groups[family])*8,'n')
    for file,data in [('screen',checks),('summary',summaries),('strata',strata),('sensitivity',sensitivity),('blocks',jack)]:append_csv(file,data)
    dump(O/'screen.json',checks)
    recheck()
    dump(O/'audit.json',dict(family=family,protocol=protocol,validation_lock=sha(P('/lock.json')),script=sha(DIR/'paired_ext.py'),frozen_bootstrap=sha(P('/compare.py')),vectorboot=sha(W/'stats.py'),independent_max_error=max(errors),results={p.name:sha(p) for p in O.iterdir() if p.is_file()},sites=audit,endpoints=len(checks),passed=sum(int(z['passed']) for z in checks),family_met=all(z['passed'] for z in checks),runtime=runtime(),status='ANALYSIS_COMPLETE'))
    log('COMPLETE',family)
if __name__=='__main__':main(sys.argv[1])
