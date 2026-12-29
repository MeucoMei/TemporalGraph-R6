"""Paired product-weight re-sampling and two simultaneous families."""
from score import *
import csv
def table(k,rows):
 with (R/(k+'.csv')).open('x',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def groups(x):
 u,v,t=x.T
 return np.unique(u,return_inverse=True)[1],np.unique(v,return_inverse=True)[1],(t-t.min())*20//(t.max()-t.min()+1)
def boot(x,meta,si):
 u,v,b=groups(meta);rng=np.random.default_rng(12401+si);ans=[]
 for i in range(0,5000,32):
  j=min(32,5000-i)
  wt=rng.exponential(size=(j,u.max()+1))[:,u]*rng.exponential(size=(j,v.max()+1))[:,v]*rng.exponential(size=(j,20))[:,b]
  ans.append((wt@x)/wt.sum(1,keepdims=True))
 return np.vstack(ans)
def sens(a,meta):
 u,v,b=groups(meta)
 def eq(k):return float(np.mean(np.bincount(k,weights=a)/np.bincount(k)))
 r=[a[b!=i].mean() for i in range(20)]
 return [eq(u),eq(v),min(r),max(r)]
def run():
 start=now();tic=time.perf_counter();lh=locked()
 receipts={s:read(R/(s+'_score.json')) for s in sites}
 for s,r in receipts.items():
  assert r['lock']==lh and r['file']==hashf(P/(s+'_out.npz'))
  assert read(R/'lock.json')['time']<r['start']
 per=[];rows=[];support=[];maxima={'primary':np.zeros(5000),'secondary':np.zeros(5000)}
 for si,s in enumerate(sites):
  for k,v in receipts[s]['support'].items():support.append(dict(site=s,group=k,**v))
  with np.load(P/(s+'_out.npz')) as d:
   y=d['metrics'];meta=d['meta']
  assert y.shape==(7,len(meta),5)
  for i,m in enumerate(methods):per.append(dict(site=s,model=m,n=len(meta),**dict(zip(metric_names,y[i].mean(0)))))
  pairs=[(m,a,b,k) for m,a,b in [('primary','F',j) for j in ['noN','noD','noX','G','C','S']]+[('secondary','C','G')] for k in metric_names]
  x=np.column_stack([y[methods.index(a),:,metric_names.index(k)]-y[methods.index(b),:,metric_names.index(k)] for _,a,b,k in pairs])
  samples=boot(x,meta,si);mu=x.mean(0);delta=samples-mu
  for j,(f,a,b,k) in enumerate(pairs):
   if k not in ('logp','mrr'):f='secondary'
   sd=float(samples[:,j].std(ddof=1))
   p=1.
   if np.ptp(x[:,j])==0:sd=0.
   if sd>0:
    maxima[f]=np.maximum(maxima[f],np.abs(delta[:,j])/sd)
    p=(1+int(sum(np.abs(delta[:,j])>=abs(mu[j]))))/5001
   su,sv,lo,hi=sens(x[:,j],meta)
   rows.append(dict(site=s,family=f,left=a,right=b,metric=k,n=len(meta),estimate=mu[j],sd=sd,p=p,source_equal=su,target_equal=sv,delete_min=lo,delete_max=hi))
 summary={};decision={}
 for f,d in maxima.items():
  crit=np.quantile(d,.95,method='linear');fam=sorted([r for r in rows if r['family']==f],key=lambda r:r['p'])
  adj=0
  for i,r in enumerate(fam):
   adj=min(1.,max(adj,r['p']*(len(fam)-i)))
   low=r['estimate']-crit*r['sd'];high=r['estimate']+crit*r['sd']
   r.update(critical=crit,p_holm=adj,lower=low,upper=high,passed=int(low>0 and adj<.05 and r['sd']>0))
  summary[f]=dict(critical=crit,n=len(fam),passed=sum(r['passed'] for r in fam))
 assert [v['n'] for v in summary.values()]==[24,46]
 for k in blocks:
  reasons=[]
  for s in sites:
   v=receipts[s]['support'][k]
   if v['variation']<200 or v['sources']<100:reasons.append(s+'_support')
   if receipts[s]['sample']['coverage']<.95:reasons.append(s+'_coverage')
   for a in rows:
    if a['family']!='primary' or a['site']!=s or a['right'] not in ['no'+k,'G','C','S']:continue
    if a['passed']!=1:reasons.append(s+'_'+a['right']+'_'+a['metric'])
    if a['right']=='no'+k and a['estimate']<.005:reasons.append(s+'_size_'+a['metric'])
  decision[k]=dict(status='NOT_ADMITTED' if reasons else 'REQUIRES_NOVELTY_REVIEW',reasons=reasons)
 for k,l in [('metrics',per),('contrasts',rows),('support',support)]:table(k,l)
 save(R/'stats.json',dict(start=start,end=now(),seconds=time.perf_counter()-tic,lock=lh,draws=5000,receipts=hashes([s+'_score.json' for s in sites]),tables=hashes(['metrics.csv','contrasts.csv','support.csv']),summary=summary,decision=decision))
 print(summary,flush=True)
if __name__=='__main__':run()
