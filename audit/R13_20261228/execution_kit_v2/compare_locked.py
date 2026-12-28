#!/usr/bin/env python3
"""Compare completed R13 locked baselines with frozen R10 D; no retraining.
Aggregate mode needs only verified receipts/ranks. Paired mode additionally needs
private R10 D rank-file paths and independently recorded SHA-256 values plus frozen inputs.
"""
import argparse,csv,json
from pathlib import Path
import numpy as np
from r13_common import R10,check,read,save,sha,newdir,need,source_fingerprints,bind_r10,verify_after
from run_baselines import METHODS,verify_dev_receipt

POOLS=('ordinary','difficult')

def ranks_file(path,expected,q_expected=None):
    check(path,expected)
    with np.load(path,allow_pickle=False) as z:q=z['event_index'].copy();r=z['ranks'].copy()
    need(q.ndim==1 and np.all(np.diff(q)>0) and r.shape==(len(q),2) and np.all(np.isfinite(r)) and np.all((r>=1)&(r<=101)) and np.all(r*2==np.round(r*2)),'Invalid rank array')
    if q_expected is not None:need(np.array_equal(q,q_expected),'Different query identities/order')
    return q,r

def bootstrap(delta,source,draws=2000,seed=9831):
    # delta [3 seeds, queries], source clusters sampled with replacement.
    # The query-weighted mean is reconstructed from cluster sums and sizes.
    _,idx=np.unique(source,return_inverse=True);counts=np.bincount(idx);ng=len(counts);sums=np.stack([np.bincount(idx,weights=x,minlength=ng) for x in delta]);rng=np.random.default_rng(seed);source_boot=[];cross_boot=[]
    for start in range(0,draws,32):
        b=min(32,draws-start);j=rng.integers(0,ng,size=(b,ng));den=counts[j].sum(1);ss=sums[:,j].sum(2).T/den[:,None];source_boot.extend(ss.mean(1));si=rng.integers(0,3,size=(b,3));cross_boot.extend(np.take_along_axis(ss,si,axis=1).mean(1))
    a=np.array(source_boot);c=np.array(cross_boot);p=min(1.,2*min((1+int((a<=0).sum()))/(draws+1),(1+int((a>=0).sum()))/(draws+1)))
    return {'clusters':ng,'source_ci':np.quantile(a,[.025,.975]).tolist(),'cross_ci':np.quantile(c,[.025,.975]).tolist(),'p_source':p}

def holm(p):
    p=np.asarray(p);o=np.argsort(p,kind='stable');a=np.minimum(1,np.maximum.accumulate(p[o]*(len(p)-np.arange(len(p)))));out=np.empty_like(a);out[o]=a;return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--d-private-manifest',type=Path)
    for key in ('inputs','frozen','runner','reference'):p.add_argument('--'+key,type=Path)
    a=p.parse_args();lock=read(a.release);need(lock['status']=='R13_BASELINE_TEST_RELEASED' and lock['source_hashes']==source_fingerprints() and set(lock['entries'])=={f'{d}/{m}' for d in R10 for m in METHODS},'Wrong or incomplete release')
    prior={(r['dataset'],r['pool']):np.array([float(r[f'seed{i}']) for i in range(3)]) for r in csv.DictReader((Path(__file__).parent/'r10_published_mrr.csv').open()) if r['arm']=='D'}
    priv=read(a.d_private_manifest) if a.d_private_manifest else None
    if priv is not None:need(all(getattr(a,k) is not None for k in ('inputs','frozen','runner','reference')),'Paired mode requires original loader and frozen inputs');need(priv['original_release_sha256']=='84072c9c32b677761c0b2fb19ee7e26845ca03b4296555cfabe1640b1e551d25','Original D release binding mismatch')
    out=newdir(a.out,[Path(lock['test_root'])]+[getattr(a,k) for k in ('inputs','frozen','runner','reference') if getattr(a,k) is not None]);rows=[];paired=[]
    for ds in R10:
        queries=None;stored={};nq=R10[ds]['qt']
        for method in METHODS:
            e=lock['entries'][f'{ds}/{method}'];check(e['receipt'],e['receipt_sha256']);verify_dev_receipt(Path(e['receipt']),ds,method);root=Path(e['test_out']);r=read(root/'receipt.json');need(r['status']=='LOCKED_TEST_COMPLETE' and r['release_sha256']==sha(a.release) and r['source_hashes']==source_fingerprints() and r['dataset']==ds and r['method']==method and r['selected']==e['selected'],'Incomplete test result')
            need(r['input_hashes']=={k:v for k,v in R10[ds].items() if k.endswith('.npz')},'Test input mismatch')
            rf={z['path']:z['sha256'] for z in r['rank_files']};names=[f'seed{i}_ranks.npz' for i in range(3)] if method=='dygformer' else ['deterministic_ranks.npz'];need(set(names)==set(rf),'Wrong score files');rr=[]
            for j,name in enumerate(names):
                q,b=ranks_file(root/name,rf[name],queries);need(len(q)==nq,'Wrong test query count');queries=q;rr.append(b)
                need(np.allclose((1/b).mean(0),r['test_results'][j]['metrics']['mrr'],rtol=0,atol=1e-12),'Published baseline MRR differs from ranks')
            stored[method]=1/np.stack(rr if len(rr)==3 else rr*3)
            for i,pool in enumerate(POOLS):
                bm=stored[method][:,:,i].mean(1);dm=prior[(ds,pool)];raw=dm-bm;rows.append({'dataset':ds,'pool':pool,'baseline':method,'D_mean':float(dm.mean()),'baseline_mean':float(bm.mean()),'D_minus_baseline':float(raw.mean()),'positive_seed_pairs':int((raw>0).sum()),'deterministic_baseline':method!='dygformer','scope':'DESCRIPTIVE_POST_R10'})
        if priv is not None:
            x=bind_r10(a,ds,'sealed_test');need(np.array_equal(x.q,queries),'Baseline ranks do not match frozen test queries');m=priv['datasets'][ds];need(m['candidate_sha256']==R10[ds]['sealed_test/candidates.npz'],'Private D candidate binding mismatch');need([s['seed'] for s in m['seeds']]==[0,1,2],'Missing D seed');D=[]
            for z in m['seeds']:
                _,r=ranks_file(z['path'],z['sha256'],queries);D.append(1/r)
            D=np.stack(D)
            for i,pool in enumerate(POOLS):need(np.allclose(D[:,:,i].mean(1),prior[(ds,pool)],rtol=0,atol=1e-10),'Private D does not reproduce published MRR')
            for method,b in stored.items():
                for i,pool in enumerate(POOLS):
                    raw=D[:,:,i]-b[:,:,i];eff=D[:,:,i]-(.98 if pool=='ordinary' else 1)*b[:,:,i];z={'dataset':ds,'baseline':method,'pool':pool,'raw_mrr_diff':float(raw.mean()),'effect':float(eff.mean()),'seed_effects':eff.mean(1).tolist(),**bootstrap(eff,x.src[x.q])};paired.append(z)
            verify_after(x,a)
    if paired:
        adjusted=holm([z['p_source'] for z in paired]);need(len(paired)==12,'Wrong extension multiplicity')
        for z,pv in zip(paired,adjusted):z['p_holm']=float(pv);z['pass']=bool(z['effect']>=(0 if z['pool']=='ordinary' else .005) and min(z['seed_effects'])>0 and z['source_ci'][0]>0 and z['cross_ci'][0]>0 and pv<.05)
    with (out/'descriptive.csv').open('x',newline='') as f:w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
    save(out/'comparison.json',{'status':'COMPLETE_PAIRED_EXTENSION' if paired else 'COMPLETE_DESCRIPTIVE_ONLY','original_R10_decision_unchanged':True,'post_R10_extension':True,'paired_endpoints':paired,'scope_note':'No independent claim from this previously evaluated test corpus. Ordinary effect is 2% noninferiority, not superiority. Paired mode assumes D private hashes were obtained from original audit, not newly selected outputs.'})
if __name__=='__main__':main()
