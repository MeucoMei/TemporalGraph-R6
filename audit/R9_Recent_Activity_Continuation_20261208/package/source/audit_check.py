"""Independent brute-force input and output checks; no test scoring."""
import argparse,json,math
from pathlib import Path
import numpy as np,pandas as pd
from diagnose import History,load,sha
from types import SimpleNamespace
out={}
for ds,raw in [('Wikipedia','/mnt/data/wikipedia.zip'),('Reddit','/mnt/data/ml_reddit.csv')]:
 p=Path('results')/ds;s,d,t,n,meta,_=load(SimpleNamespace(dataset=ds,data=raw,r6_root=None));H=History(s,d,t);r=np.random.default_rng(1291);q=np.sort(r.choice(H.q,100,replace=False));checks=0
 for k,u,w,now,allowed,dc,dd,dm,sd,sm,first in H.replay(q):
  old=t<now;recent=old&(t>=now-86400);month=old&(t>=now-2592000);np.testing.assert_array_equal(dc,np.bincount(d[old],minlength=H.nd));np.testing.assert_array_equal(dd,np.bincount(d[recent],minlength=H.nd));np.testing.assert_array_equal(dm,np.bincount(d[month],minlength=H.nd));assert sd==int(np.count_nonzero(recent&(s==u))) and sm==int(np.count_nonzero(month&(s==u)));assert set(allowed)==set(d[old])-set(d[(s==u)&(t<=now)]);assert not np.any(old&(s==u)&(d==w));assert np.any(old&(s==u)) and np.any(old&(d==w));checks+=1
 with np.load(p/'query_metrics.npz') as z:
  q=z['event_index'];assert np.all(q>=n) and np.all(q<len(t)) and len(q)==len(np.unique(q));np.testing.assert_array_equal(s[q],z['source']);m=z['metrics'];assert np.isfinite(m).all() and np.all((m[:,:,:, :,0]>0)&(m[:,:,:, :,0]<=1)) and np.all((m[:,:,:,:,1]>=0)&(m[:,:,:,:,1]<=1));arms=z['arms'].tolist();pools=z['pools'].tolist();df=pd.read_csv(p/'metrics.csv')
  for _,a in df.iterrows():
   v=m[int(a.seed),arms.index(a.arm),pools.index(a.pool)];np.testing.assert_allclose([a.mrr,a.auc,a.nll],v.mean(0),rtol=1e-12,atol=1e-12)
  for seed in range(3):np.testing.assert_allclose(z['exact_count_win'][seed,arms.index('C')][np.isfinite(z['exact_count_win'][seed,arms.index('C')])],.5)
  out[ds]={'status':'PASS','brute_force_strict_history_checks':checks,'metrics_recomputed':len(df),'validation_query_count':len(q),'query_metrics_sha256':sha(p/'query_metrics.npz'),'exact_count_baseline_ties':'PASS'}
Path('results/independent_check.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
