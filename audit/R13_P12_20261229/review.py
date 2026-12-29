"""Post-score integrity audit. No new endpoint, learner, association test or threshold."""
from score import *
import csv
def chronological(site):
 # A second loop based on sets of undirected adjacent pairs and active sender histories.
 f=P/(site+'_input.npz');assert hashf(f)==read(R/(site+'_archive.json'))['data']
 with np.load(f) as d:x=d['meta']
 seen=set();last={};eligible=[];fit=0;allq=0
 times,starts=np.unique(x[:,0],return_index=True)
 assert np.all(np.diff(x[:,0])>=0)
 for t,i,j in zip(times,starts,np.r_[starts[1:],len(x)]):
  edges=set();q=set()
  for at,u,v,p,root,late,n,a in x[i:j]:
   if p>=0:assert p<i and x[p,0]<t and x[p,1]==v and root==x[p,4]
   if v<0 or u==v:continue
   edges.add((u,v))
   if not late and dt(3)<=t<dt(13):q.add((u,v))
  if q:
   a={k for k,z in last.items() if t-30*day<=z<t}
   for u,v in sorted(q):
    if (u,v) in seen or u not in a or v not in a:continue
    allq+=1
    options=[z for z in sorted(a) if z!=u and (u,z) not in seen and (u,z) not in edges]
    if len(options)<19:continue
    if t<dt(9):fit+=1
    else:eligible.append(((u,v,t),options))
  for u,v in edges:seen.update([(u,v),(v,u)])
  for u in x[i:j,1]:last[u]=t
 assert fit==read(R/(site+'_fit.json'))['sample']['n']
 with np.load(P/(site+'_out.npz')) as d:
  meta=d['meta'];ca=d['candidates'];y=d['metrics']
 assert allq==fit+len(meta) and len(meta)==len(eligible)
 for (k,opts),row,arr in zip(eligible,meta,ca):
  assert k==tuple(row) and len(set(arr))==20 and set(arr[1:]).issubset(opts)
 return dict(fit=fit,heldout=len(meta),alternatives_verified=len(meta)*19,tied_valid_records=int((np.diff(x[:,0])==0).sum()),max_batch=int(np.diff(np.r_[starts,len(x)]).max()),time_blocks_occupied=len(set((meta[:,2]-meta[:,2].min())*20//(meta[:,2].max()-meta[:,2].min()+1)))),meta,y
def main():
 tic=time.perf_counter();start=now();checks={};errs=[]
 assert locked()==read(R/'stats.json')['lock']
 with (R/'contrasts.csv').open(encoding='utf8') as h:rows=list(csv.DictReader(h))
 maxima={a:np.zeros(5000) for a in ('primary','secondary')}
 for si,site in enumerate(sites):
  checks[site],meta,y=chronological(site)
  rowsite=[a for a in rows if a['site']==site]
  U,V,T=meta.T
  ix=[np.unique(z,return_inverse=True)[1] for z in [U,V]]
  ix.append(np.floor(20*(T-T.min())/(1+np.ptp(T))).astype(int))
  rng=np.random.default_rng(12401+si)
  x=np.stack([y[methods.index(r['left']),:,metric_names.index(r['metric'])]-y[methods.index(r['right']),:,metric_names.index(r['metric'])] for r in rowsite])
  out=[]
  for i in range(0,5000,32):
   k=min(32,5000-i)
   weights=np.ones((k,len(meta)))
   for j,ind in enumerate(ix):weights*=rng.standard_exponential((k,max(ind)+1 if j<2 else 20))[:,ind]
   out.append(x@(weights.T/weights.sum(1)))
  values=np.hstack(out);err=values-x.mean(1,keepdims=True)
  for j,r in enumerate(rowsite):
   sd=np.std(values[j],ddof=1)
   errs.append(abs(sd-float(r['sd'])))
   if not np.ptp(x[j]):continue
   p=(1+np.count_nonzero(abs(err[j])>=abs(x[j].mean())))/5001
   errs.append(abs(float(r['p'])-p))
   f=r['family'];maxima[f]=np.maximum(maxima[f],abs(err[j])/sd)
 for f,z in maxima.items():
  e=sorted(z);q=.95*4999;lo=int(q)
  errs.append(abs(float(read(R/'stats.json')['summary'][f]['critical'])-((1-q+lo)*e[lo]+(q-lo)*e[lo+1])))
 assert max(errs)<1e-9
 save(R/'review.json',dict(start=start,end=now(),seconds=time.perf_counter()-tic,source=hashes(['review.py','stats.json','recheck.json']),independent_risk_sets=checks,bootstrap_max_error=max(errs),status='PASS'))
if __name__=='__main__':main()
