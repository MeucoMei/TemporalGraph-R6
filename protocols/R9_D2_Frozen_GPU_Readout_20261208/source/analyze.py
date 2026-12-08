#!/usr/bin/env python3
"""Query-aligned paired diagnostics; no test scores used."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
COMPARISONS=[('CT','C',True),('CTS','CT',True),('CAT','CA',True),('CATS','CAT',True),('C1','C',False),('CT','C1',False)]
def bootstrap(diff,src,rng,B=2000):
 unique,inv=np.unique(src,return_inverse=True);n=len(unique);counts=np.bincount(inv);sums=np.stack([np.bincount(inv,weights=x,minlength=n) for x in diff]);base=sums.mean(0);boot=[];cross=[]
 for start in range(0,B,100):
  b=min(100,B-start);ix=rng.integers(n,size=(b,n));den=counts[ix].sum(1);boot.extend((base[ix].sum(1)/den).tolist());seed=rng.integers(3,size=(b,3));weights=np.stack([(seed==i).mean(1) for i in range(3)],axis=1);cross.extend((np.sum(weights*np.stack([x[ix].sum(1) for x in sums],axis=1),axis=1)/den).tolist())
 boot=np.array(boot);cross=np.array(cross);p=min(1.,2*min((1+(boot<=0).sum())/(B+1),(1+(boot>=0).sum())/(B+1)));return np.quantile(boot,[.025,.975]),np.quantile(cross,[.025,.975]),p,n

def main(root):
 rows=[];summ=[];rdrows=[];raw=[];rng=np.random.default_rng(9831)
 for f in sorted(root.glob('*/execution.json')):
  ds=f.parent.name;meta=json.loads((f.parent/'input_audit.json').read_text());exe=json.loads(f.read_text());assert exe['status']=='COMPLETE';assert exe['fits']==21;assert exe['converged']==21,'Nonconverged fit: cannot pass diagnostic'
  raw.append(pd.read_csv(f.parent/'metrics.csv'));rd=json.loads((f.parent/'redundancy.json').read_text());r={'dataset':ds,'train_first':meta['train_first'],'validation_first':meta['val_first'],'train_eligible':meta['train_eligible'],'val_eligible':meta['val_eligible'],'train_used':meta['train_used'][0],'val_used':meta['val_used'],'val_sources':meta['val_sources'],'train_30d_eq_total':meta['train_n30_eq_count']/meta['train_first'],'validation_30d_eq_total':meta['val_n30_eq_count']/meta['val_first'],'uniform_negative_30d_eq_total':sum(x['uniform_n30_eq_count'] for x in rd)/sum(x['uniform_slots'] for x in rd),'exact_count_query_coverage':np.mean([x['exact_queries']/meta['val_used'] for x in rd]),'recent_diff_given_exact_count':np.mean([x['exact_recent_var_queries']/max(x['exact_queries'],1) for x in rd]),'exact_count_pairs_mean':np.mean([x['exact_pairs'] for x in rd]),'runtime_s':exe['runtime_seconds']};rdrows.append(r)
  with np.load(f.parent/'query_metrics.npz') as z:
   A=z['arms'].tolist();P=z['pools'].tolist();src=z['source'];m=z['metrics'];ex=z['exact_count_win']
   for arm in A:
    for pool in P:
     i=A.index(arm);j=P.index(pool);v=m[:,i,j];ee=ex[:,i];summ.append({'dataset':ds,'arm':arm,'pool':pool,'mrr':v[:,:,0].mean(),'mrr_seed_sd':v[:,:,0].mean(1).std(ddof=1),'auc':v[:,:,1].mean(),'nll':v[:,:,2].mean(),'exact_count_win':np.nanmean(ee) if pool=='near' and np.isfinite(ee).any() else np.nan})
   for hi,lo,core in COMPARISONS:
    for j,pool in enumerate(P):
     diff=m[:,A.index(hi),j]-m[:,A.index(lo),j];seed=diff[:,:,0].mean(1);sc,cr,p,n=bootstrap(diff[:,:,0],src,rng);rows.append({'dataset':ds,'contrast':hi+'-'+lo,'core':core,'pool':pool,'mrr_gain':seed.mean(),'seed0':seed[0],'seed1':seed[1],'seed2':seed[2],'positive_seeds':int((seed>0).sum()),'source_ci_low':sc[0],'source_ci_high':sc[1],'cross_ci_low':cr[0],'cross_ci_high':cr[1],'p_source':p,'source_clusters':n,'auc_gain':diff[:,:,1].mean(),'nll_change':diff[:,:,2].mean()})
 if not rows:raise RuntimeError('No completed datasets')
 df=pd.DataFrame(rows);idx=df.index[df.core].tolist();order=sorted(idx,key=lambda i:df.loc[i,'p_source']);prev=0
 for rank,i in enumerate(order):prev=max(prev,min(1.,(len(order)-rank)*df.loc[i,'p_source']));df.loc[i,'p_holm']=prev
 df['endpoint_pass']=df.core & (df.mrr_gain>=.005) & (df.positive_seeds==3)&(df.source_ci_low>0)&(df.cross_ci_low>0)&(df.p_holm<.05)
 df.to_csv(root/'contrasts.csv',index=False);pd.DataFrame(summ).to_csv(root/'model_summary.csv',index=False);pd.DataFrame(rdrows).to_csv(root/'redundancy_summary.csv',index=False);pd.concat(raw).to_csv(root/'all_seed_metrics.csv',index=False)
 gates=[]
 for ds in sorted(df.dataset.unique()):
  for arm,sens in [('CT-C','CAT-CA'),('CTS-CT','CATS-CAT')]:
   x=df[(df.dataset==ds)&(df.contrast==arm)];y=df[(df.dataset==ds)&(df.contrast==sens)];gates.append({'dataset':ds,'contrast':arm,'both_pools_pass':bool(x.endpoint_pass.all()),'age_sensitivity_both_positive':bool((y.mrr_gain>0).all()),'diagnostic_pass':bool(x.endpoint_pass.all() and (y.mrr_gain>0).all())})
 info={'completed_datasets':sorted(df.dataset.unique()),'core_holm_family':len(idx),'core_pass':int(df.endpoint_pass.sum()),'diagnostic_gates':gates,'lastfm_pending':'LastFM' not in set(df.dataset),'test_scores_read':False,'neural_network_fit':False,'not_independent_confirmation':True};(root/'summary.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);a=p.parse_args();main(a.root)
