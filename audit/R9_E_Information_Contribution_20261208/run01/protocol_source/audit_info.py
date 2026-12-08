#!/usr/bin/env python3
"""R9-E: post-D2 exploratory CPU attribution. Never loads a TGN checkpoint."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1'
os.environ['NVIDIA_VISIBLE_DEVICES']='void'
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='2'
import argparse, csv, time
from common import *
from cpu_readout import load_original, sealed

# Public byte-level pins from e6efcf9/run02/SHA256SUMS.txt.
RELEASE='8aad1da492bb2c1d91a1ec8b8492d10c90b0bfe71635d6c7e5b93c5da2d1e380'
JOINT='b845662b14e13944770fb0481dddd187ef2f01a5707814c4dbf62b9709eca541'
CPU_RECEIPTS={
('Wikipedia',0):'d8990fa7c1fb1fb5246283f0682214d50bf7d2a86303234e6d669fffdb2b604d',
('Wikipedia',1):'3fa80408400283e05e5161210daecf229a5a09041c82cfb6b265c0715ab61b7b',
('Wikipedia',2):'ad939696d27d89d2016069ce8713c09c9a7def08de6d18bbf7331d277ac23ccd',
('LastFM',0):'16c4fd0d2bc166e7ae1ea4499480382a78257adf6fa1fdc7538bfd3a6d144bde',
('LastFM',1):'cf881336d7073fcfc6d249a7525c30850254beda0b031b0decb45c4687c850eb',
('LastFM',2):'6cdd2fd3733d2a891c5d574aca481bd4f2a034212ca3f1222037faa5107298ef',
}
ARMS=('A','T','TC','TG','B','D')
COLS={'T':[0],'TC':[0,1,2,3,4],'TG':[0,5,6],'B':list(range(7)),'D':list(range(8))}
NEW=('T','TC','TG')
# Compare all prespecified effects, including interaction and relative dominance.
EFFECTS={
'C_without_G':{'TC':1,'T':-1},
'G_without_C':{'TG':1,'T':-1},
'C_given_G':{'B':1,'TG':-1},
'G_given_C':{'B':1,'TC':-1},
'C_group_average':{'TC':.5,'T':-.5,'B':.5,'TG':-.5},
'G_group_average':{'TG':.5,'T':-.5,'B':.5,'TC':-.5},
'C_minus_G':{'TC':1,'TG':-1},
'C_G_interaction':{'B':1,'TC':-1,'TG':-1,'T':1},
}

def load_history(root,ds):
    """Same frozen event/candidate identity and chronological truncation as D2, no node/edge feature files."""
    eh,vh,split=PINS[ds];folder=root/'protocol/r6_candidates'/ds
    p=folder/'all_positive_events.npz';v=folder/'validation_candidates.npz'
    require(sha(p)==eh and sha(v)==vh,'Frozen event/candidate hash mismatch')
    train_end,val_end=np.cumsum(split)[:2]
    with np.load(p,allow_pickle=False) as f:
        require(np.array_equal(f['split'],np.repeat(np.arange(3),split)),'Frozen split mismatch')
        s,d,t=(f[k][:val_end].copy() for k in ('src','dst','timestamp'))
    require(np.all(np.diff(t)>=0) and t[train_end-1]<t[train_end],'Chronology mismatch')
    with np.load(v,allow_pickle=False) as f:
        q=f['event_index'].copy();cand=np.stack((f['ordinary'],f['difficult']),axis=1)
        require(len(q)==(1345 if ds=='Wikipedia' else 19648) and cand.shape==(len(q),2,100),'Candidate shape mismatch')
        require(np.all(q>=train_end) and np.all(q<val_end) and len(np.unique(q))==len(q) and np.all(np.diff(t[q])>=0),'Query scope mismatch')
        for k,x in [('src',s),('dst',d),('timestamp',t)]:require(np.array_equal(x[q],f[k]),'Candidate identity mismatch '+k)
    return SimpleNamespace(src=s,dst=d,ts=t,train_end=int(train_end),val_end=int(val_end)),q,cand


def check_d2(root,gh):
    require(sealed(root,gh)==RELEASE,'Not the released run02 logits')
    path=root/'readout/joint.json';require(sha(path)==JOINT,'D2 joint bytes changed')
    j=read(path);require(j['status']=='NOT_SUPPORTED' and j['supported']==6 and j['endpoint_count']==8 and j['independent_confirmation'] is False,'Original D2 conclusion changed')
    require(j['r9_summary_sha256']==gh,'Original D2 R9 gate mismatch')
    for ds,seed in ORDER:
        p=root/'readout'/ds/f'seed{seed}';r=read(p/'receipt.json')
        require(sha(p/'receipt.json')==CPU_RECEIPTS[(ds,seed)],'Original CPU receipt changed')
        require(r['status']=='COMPLETE' and r['dataset']==ds and r['seed']==seed and r['r9_summary_sha256']==gh and r['gpu_release_sha256']==RELEASE and r['export_receipt_sha256']==sha(export_paths(root,ds,seed)/'export_receipt.json'),'Original D2 identity mismatch')
        require(not r['gpu_used'] and not r['neural_fit'] and not r['test_scores_read'] and r['upstream_gpu_inference'] is True,'Original D2 scope mismatch')
        require(sha(p/'late_metrics.npz')==r['metrics_sha256'] and sha(p/'cpu_parity.json')==r['parity_sha256'],'Original metrics or parity changed')
        require(set(r['fit_sha256'])=={'B','D'},'Original B/D receipt mismatch')
        for arm in ('B','D'):require(sha(p/f'{arm}_fit.json')==r['fit_sha256'][arm],'Original coefficient file changed')
    return j


def projected(ro,F,mask,arm,coef):
    cols=COLS[arm];require(np.asarray(coef).shape==(len(cols),) and np.isfinite(coef).all() and coef[0]>0,'Invalid coefficients')
    # B/D match the exact R9-D2 slicing and einsum path.
    X=F[mask,:,:,:len(cols)] if arm in ('B','D') else np.take(F[mask],cols,axis=-1)
    return ro.score_metrics(np.einsum('qpkf,f->qpk',X.astype(float),np.asarray(coef,dtype=float),optimize=True))


def same_metrics(m,old):
    require(m.shape==old.shape and np.isfinite(m).all() and np.isfinite(old).all(),'Metric shape or finiteness mismatch')
    require(np.array_equal(m[...,:2],old[...,:2]),'D2 rank/AUC reproduction failed')
    require(np.allclose(m[...,2],old[...,2],rtol=0,atol=1e-9),'D2 NLL reproduction failed')


def fit_and_evaluate(ro,F,z,early,late,old,coeff,receipt_sink=None):
    """Reuse B/D, never refit them. Fit only the three audit controls."""
    rankA,mA=ro.score_metrics(z[late]);m={'A':mA};receipts={}
    for arm in ('B','D'):
        _,m[arm]=projected(ro,F,late,arm,coeff[arm]);same_metrics(m[arm],old[['A','B','D'].index(arm)])
    same_metrics(mA,old[0])
    for arm in NEW:
        xx=np.take(F[early,0],COLS[arm],axis=-1);begin=time.perf_counter();b,r=ro.fit_readout(xx)
        r['seconds']=time.perf_counter()-begin;r['columns']=COLS[arm];receipts[arm]=r
        if receipt_sink is not None:receipt_sink(arm,r)
        require(r['converged'] and b[0]>0 and np.isfinite(b).all(),arm+' did not converge')
        rank,m[arm]=projected(ro,F,late,arm,b)
        if arm=='T':require(np.array_equal(rank,rankA) and np.array_equal(m[arm][...,:2],mA[...,:2]),'Positive temperature rank invariance failed')
    arr=np.stack([m[a] for a in ARMS])
    # Efficiency identity, verified per query and per metric before aggregation.
    eff=effects(arr[:,None,...])
    require(np.allclose(eff['C_group_average']+eff['G_group_average'],arr[4:5]-arr[1:2],rtol=0,atol=1e-12),'Attribution identity failed')
    return arr,receipts


def effects(m):
    return {name:sum(w*m[ARMS.index(arm)] for arm,w in terms.items()) for name,terms in EFFECTS.items()}


def one(root,out,ro,ds,seed,gh,data,q,X):
    p=export_paths(root,ds,seed);oldp=root/'readout'/ds/f'seed{seed}';r=read(oldp/'receipt.json')
    with np.load(p/'validation_logits_PRIVATE.npz',allow_pickle=False) as f:
        require(set(f.files)=={'event_index','logits'} and np.array_equal(f['event_index'],q),'Private validation export identity mismatch')
        z=f['logits'].copy()
    require(z.shape==X.shape[:-1] and z.dtype==np.float32 and np.isfinite(z).all(),'Invalid sealed logit tensor')
    qt=data.ts[q];cutoff=qt[len(q)//2];early=qt<cutoff;late=~early
    require((int(early.sum()),int(late.sum()),float(cutoff))==(r['early_queries'],r['late_queries'],r['cutoff']),'Original time split changed')
    with np.load(oldp/'late_metrics.npz',allow_pickle=False) as f:
        require(f['arms'].tolist()==['A','B','D'] and np.array_equal(f['event_index'],q[late]) and np.array_equal(f['source'],data.src[q[late]]),'D2 query binding mismatch')
        old=f['metrics'].copy()
    require(old.shape==(3,int(late.sum()),2,3),'Old metric tensor mismatch')
    coef={arm:np.asarray(read(oldp/f'{arm}_fit.json')['coefficients'],dtype=float) for arm in ('B','D')}
    require(all(read(oldp/f'{arm}_fit.json')['converged'] for arm in ('B','D')),'Old B/D not converged')
    F=np.concatenate((z[...,None],X),axis=-1)
    d=out/'private'/ds/f'seed{seed}';d.mkdir(parents=True,exist_ok=False)
    arr,fits=fit_and_evaluate(ro,F,z,early,late,old,coef,lambda arm,rec:save(d/f'{arm}_fit_PRIVATE.json',rec))
    with (d/'query_metrics_PRIVATE.npz').open('xb') as stream:np.savez_compressed(stream,arms=np.asarray(ARMS),event_index=q[late],source=data.src[q[late]],metrics=arr)
    return arr, data.src[q[late]].copy(), {'dataset':ds,'seed':seed,'status':'COMPLETE','new_fits':3,'new_fits_converged':3,'reused_B_D':True,'rank_auc_exact_A_B_D':True,'positive_temperature_rank_invariant':True,'early_queries':int(early.sum()),'late_queries':int(late.sum()),'cutoff':float(cutoff),'old_cpu_receipt_sha256':sha(oldp/'receipt.json'),'logits_sha256':read(p/'export_receipt.json')['logits_sha256'],'metrics_sha256':sha(d/'query_metrics_PRIVATE.npz'),'new_fit_sha256':{a:sha(d/f'{a}_fit_PRIVATE.json') for a in NEW},'test_scores_read':False,'gpu_used':False,'neural_fit':False,'new_tgn_inference':False,'fit_seconds':{a:fits[a]['seconds'] for a in NEW}}


def csv_save(p,rows):
    with p.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def summarize(ro,blocks,oldjoint,out):
    rng=np.random.default_rng(9831);rows=[];means=[];decomp=[]
    # m axes: arm, seed, query, pool, metric
    for ds in DATASETS:
        vals,src=blocks[ds];m=np.stack(vals,axis=1);e=effects(m)
        require(np.allclose(e['C_group_average']+e['G_group_average'],m[4]-m[1],rtol=0,atol=1e-12),'Group attribution not additive')
        for k,pool in enumerate(('ordinary','difficult')):
            for i,arm in enumerate(ARMS):
                v=m[i,:,:,k,:];seed=v.mean(1);means.append({'dataset':ds,'pool':pool,'arm':arm,'mrr':float(v[...,0].mean()),'auc':float(v[...,1].mean()),'nll':float(v[...,2].mean()),'seed_mrr':seed[:,0].tolist()})
                if arm in ('A','B','D'):
                    old=next(x for x in oldjoint['metrics'] if (x['dataset'],x['pool'],x['arm'])==(ds,pool,arm))
                    require(np.allclose([means[-1][f] for f in ('mrr','auc','nll')],[old[f] for f in ('mrr','auc','nll')],rtol=0,atol=1e-9) and np.allclose(seed[:,0],old['seed_mrr'],rtol=0,atol=1e-12),'Public D2 aggregate reproduction failed')
            for name,ev in e.items():
                v=ev[:,:,k,:];diff=v[...,0];sd=diff.mean(1);sc,cr,p,n=ro.bootstrap(diff,src,rng)
                rows.append({'dataset':ds,'pool':pool,'effect_name':name,'mrr_effect':float(diff.mean()),'seed_effects':sd.tolist(),'positive_seeds':int((sd>0).sum()),'negative_seeds':int((sd<0).sum()),'source_ci':sc.tolist(),'cross_ci':cr.tolist(),'source_clusters':int(n),'p_source':float(p),'auc_effect':float(v[...,1].mean()),'nll_effect':float(v[...,2].mean())})
            decomp.append({'dataset':ds,'pool':pool,'B_minus_A_mrr':float((m[4,:,:,k,0]-m[0,:,:,k,0]).mean()),'T_minus_A_mrr':float((m[1,:,:,k,0]-m[0,:,:,k,0]).mean()),'T_minus_A_nll':float((m[1,:,:,k,2]-m[0,:,:,k,2]).mean()),'C_group_average_mrr':float(e['C_group_average'][:,:,k,0].mean()),'G_group_average_mrr':float(e['G_group_average'][:,:,k,0].mean()),'interaction_mrr':float(e['C_G_interaction'][:,:,k,0].mean()),'D_minus_B_mrr':float((m[5,:,:,k,0]-m[4,:,:,k,0]).mean())})
    require(len(rows)==32,'Incomplete multiplicity family')
    adj=0.
    for i,r in enumerate(sorted(rows,key=lambda r:r['p_source'])):
        adj=min(1.,max(adj,(len(rows)-i)*r['p_source']));r['p_holm']=adj
        if adj<.05 and r['source_ci'][0]>0 and r['cross_ci'][0]>0 and r['positive_seeds']==3:r['directional_evidence']='POSITIVE'
        elif adj<.05 and r['source_ci'][1]<0 and r['cross_ci'][1]<0 and r['negative_seeds']==3:r['directional_evidence']='NEGATIVE'
        else:r['directional_evidence']='INCONCLUSIVE'
    result={'status':'COMPLETE_EXPLORATORY_ATTRIBUTION','original_d2_status':'NOT_SUPPORTED','original_d2_supported_endpoints':6,'original_d2_endpoint_count':8,'independent_confirmation':False,'original_d2_joint_sha256':JOINT,'original_gpu_release_sha256':RELEASE,'new_cpu_fits':18,'new_tgn_fits':0,'new_tgn_inference':0,'gpu_used':False,'test_scores_read':False,'holm_family':32,'metrics':means,'contrasts':rows,'decomposition':decomp}
    csv_save(out/'metrics.csv',means);csv_save(out/'contrasts.csv',rows);csv_save(out/'decomposition.csv',decomp);save(out/'audit_joint.json',result)


def selftest(ro):
    rng=np.random.default_rng(98425);n=360;k=101
    # Eight columns follow the original D2 ordering; generated, not real graph observations.
    F=rng.normal(size=(n,2,k,8)).astype(np.float32);F[:,1,0]=F[:,0,0]
    # Simulate known count/age effects and ordinary training labels in slot zero.
    for i in range(n):
        s=F[i,0];v=s[:,0]+1.2*s[:,1]+.65*s[:,5]+rng.gumbel(size=k);p=int(v.argmax());s[[0,p]]=s[[p,0]];F[i,1,0]=s[0]
    early=np.arange(n)<180;late=~early;z=F[...,0].copy();coeff={a:ro.fit_readout(F[early,0,:,:len(COLS[a])])[0] for a in ('B','D')}
    old=np.stack([ro.score_metrics(z[late])[1]]+[projected(ro,F,late,a,coeff[a])[1] for a in ('B','D')])
    arr,receipts=fit_and_evaluate(ro,F,z,early,late,old,coeff)
    require(np.array_equal(arr[0,...,:2],arr[1,...,:2]),'Synthetic rank invariance failed')
    bad=old.copy();bad[1,0,0,0]+=0.01
    rejected=False
    try:fit_and_evaluate(ro,F,z,early,late,bad,coeff)
    except RuntimeError as e:rejected='reproduction failed' in str(e)
    require(rejected,'Changed original metrics were not rejected')
    # Check exact tie handling and positive scalar invariance explicitly.
    r0,_=ro.score_metrics(np.array([[0.,0.,1.,-1.]]));r1,_=ro.score_metrics(np.array([[0.,0.,1.,-1.]])*2.5)
    require(r0[0]==2.5 and np.array_equal(r0,r1),'Tie invariance failed')
    print(json.dumps({'status':'PASS_SYNTHETIC_ONLY','new_fits_converged':len(receipts),'temperature_invariance':True,'tie_invariance':True,'B_D_reconstruction':True,'modified_metric_rejected':True,'additive_group_decomposition':True,'real_logits_read':False}),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['selftest','run']);p.add_argument('--r9-results',type=Path);p.add_argument('--d2-root',type=Path);p.add_argument('--root',type=Path);p.add_argument('--out',type=Path);a=p.parse_args()
    ro,env=load_original(a.action=='run')
    if a.action=='selftest':selftest(ro);return
    require(all(getattr(a,k) is not None for k in ('r9_results','d2_root','root','out')),'Missing arguments')
    require(not a.out.resolve().is_relative_to(a.d2_root.resolve()) and not a.out.resolve().is_relative_to(a.root.resolve()) and not a.out.exists(),'Use an independent NEW output root')
    gh=gate(a.r9_results);require(ro.gate(a.r9_results)==gh,'R9 gate mismatch');j=check_d2(a.d2_root,gh)
    a.out.mkdir(parents=True,exist_ok=False);save(a.out/'environment.json',env);selftest(ro);blocks={};receipts=[]
    for ds in DATASETS:
        data,q,cand=load_history(a.root,ds);_,X=ro.features(data,q,cand);del cand
        vals=[];src0=None
        for seed in range(3):
            arr,src,r=one(a.d2_root,a.out,ro,ds,seed,gh,data,q,X);vals.append(arr);receipts.append(r);save(a.out/f'{ds}_seed{seed}_receipt.json',r)
            if src0 is None:src0=src
            else:require(np.array_equal(src,src0),'Seed query pairing failed')
            print(ds,seed,'COMPLETE',flush=True)
        blocks[ds]=(vals,src0);del X,data,q
    summarize(ro,blocks,j,a.out);save(a.out/'execution.json',{'status':'COMPLETE','new_fits':18,'converged':18,'new_gpu_inference':0,'neural_fit':False,'gpu_used':False,'test_scores_read':False,'independent_confirmation':False,'original_d2_status':'NOT_SUPPORTED','receipts':receipts})
    print('COMPLETE_EXPLORATORY_ATTRIBUTION',flush=True)

if __name__=='__main__':main()
