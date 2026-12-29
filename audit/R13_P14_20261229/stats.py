from score import *
import csv
def table(k,rows):
 with (R/(k+'.csv')).open('x',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def readout(s,p):
 r=read(R/(s+'_score.json'));f=P/(s+'_'+p+'_out.npz')
 assert r['lock']==locked() and hashf(f)==r['outputs'][p] and read(R/'lock.json')['time']<r['start']
 with np.load(f) as z:
  m=z['meta'];assert len(m)==r['sample'][p]['n'] and np.all(z['ids'][:,0]==m[:,1])
  return m,z['metrics'],z['age'],z['role'][:,:,0],z['waiting'][:,:,0]
def clusters(x):
 u,v,t=x.T
 return np.unique(u,return_inverse=True)[1],np.unique(v,return_inverse=True)[1],(t-dt(9))*20//(dt(13)-dt(9))
def sens(a,meta):
 u,v,b=clusters(meta)
 def eq(k):return float(np.mean(np.bincount(k,weights=a)/np.bincount(k)))
 r=[float(a[b!=i].mean()) for i in range(20)]
 return [eq(u),eq(v),min(r),max(r)]
def boot(ds,si):
 size=len(ds[0][0]);all_m=np.concatenate([m for m,x in ds])
 u,v,b=clusters(all_m);assert b.min()>=0 and b.max()<20
 rng=np.random.default_rng(14401+si);res=[[],[]]
 for i in range(0,5000,32):
  j=min(32,5000-i)
  wt=rng.exponential(size=(j,u.max()+1))[:,u]*rng.exponential(size=(j,v.max()+1))[:,v]*rng.exponential(size=(j,20))[:,b]
  for ind,(_,x) in enumerate(ds):
   w=wt[:,:size] if not ind else wt[:,size:]
   res[ind].append((w@x)/w.sum(1,keepdims=True))
 return [np.vstack(a) for a in res]
def desc(s,p,ages,role,wait,states,pairs):
 age=np.digitize(ages,[3600,86400],right=True)
 for op in range(2):
  for j,k in enumerate(['hour','day','older']):
   a=(role==op)&(age==j)
   for w in range(2):
    mask=a&(wait==w)
    n=int(mask.sum());cases=int(mask[:,0].sum())
    states.append(dict(site=s,pool=p,opener=op,age=k,unanswered=w,entries=n,cases=cases,case_fraction=cases/n if n else ''))
    ok=mask[:,0,None]&a[:,1:]&(wait[:,1:]!=w)
    pairs.append(dict(site=s,pool=p,opener=op,age=k,case_unanswered=w,queries=int(ok.any(1).sum()),discordant_pairs=int(ok.sum())))
def run():
 lh=locked();start=now();t=time.perf_counter()
 metrics=[];rows=[];states=[];pairs=[];support=[];maxima={'primary':np.zeros(5000),'secondary':np.zeros(5000)}
 contrasts=[('T',m) for m in ['B','R','S','W']]+[('T','G'),('B','G'),('R','B'),('W','B')]
 specs=[('primary' if j<4 and h<2 else 'secondary',a,b,k) for j,(a,b) in enumerate(contrasts) for h,k in enumerate(metric_names)]
 for si,s in enumerate(active_sites):
  data=[]
  for p in pools:
   m,y,age,role,wait=readout(s,p)
   desc(s,p,age,role,wait,states,pairs)
   for stage in ['fit','score']:
    rec=read(R/(s+'_'+stage+'.json'))['sample'][p]
    support.append(dict(site=s,pool=p,phase=stage,**rec))
   for i,k in enumerate(methods+['recent_only']):
    v=dict(zip(metric_names,y[i].mean(0)))
    if k=='recent_only':v['logp']=''
    metrics.append(dict(site=s,pool=p,model=k,n=len(m),**v))
   x=np.column_stack([y[methods.index(a),:,metric_names.index(k)]-y[methods.index(b),:,metric_names.index(k)] for _,a,b,k in specs])
   data.append((m,x))
  for p,(meta,x),samples in zip(pools,data,boot(data,si)):
   mu=x.mean(0);delta=samples-mu
   for j,(f,a,b,k) in enumerate(specs):
    sd=float(samples[:,j].std(ddof=1));pv=1.
    if np.ptp(x[:,j])==0:sd=0.
    if sd>0:
     maxima[f]=np.maximum(maxima[f],np.abs(delta[:,j])/sd)
     pv=(1+int(sum(np.abs(delta[:,j])>=abs(mu[j]))))/5001
    su,sv,lo,hi=sens(x[:,j],meta)
    rows.append(dict(site=s,pool=p,family=f,left=a,right=b,metric=k,n=len(meta),estimate=mu[j],sd=sd,p=pv,source_equal=su,target_equal=sv,delete_min=lo,delete_max=hi))
 summary={}
 for f,d in maxima.items():
  crit=float(np.quantile(d,.95,method='linear'));fam=sorted([r for r in rows if r['family']==f],key=lambda r:r['p'])
  adj=0
  for i,r in enumerate(fam):
   adj=min(1.,max(adj,r['p']*(len(fam)-i)))
   lo=r['estimate']-crit*r['sd'];hi=r['estimate']+crit*r['sd']
   r.update(critical=crit,p_holm=adj,lower=lo,upper=hi,passed=int(lo>0 and adj<.05 and r['sd']>0))
  summary[f]=dict(critical=crit,n=len(fam),passed=sum(r['passed'] for r in fam))
 assert [v['n'] for v in summary.values()]==[32,128]
 reasons=[]
 for r in support:
  if r['phase']!='score':continue
  tag=r['site']+'_'+r['pool']
  if r['variable_sources']<100 or r['variation']<200:reasons.append(tag+'_support')
  if r['coverage']<.95:reasons.append(tag+'_coverage')
 for r in rows:
  if r['family']!='primary':continue
  tag='_'.join(r[k] for k in ['site','pool','right','metric'])
  if not r['passed']:reasons.append(tag+'_uncertain')
  if r['right']=='R' and r['estimate']<.005:reasons.append(tag+'_size')
 files=[]
 for k,ls in [('metrics',metrics),('support',support),('contrasts',rows),('states',states),('matched',pairs)]:table(k,ls);files.append(k+'.csv')
 save(R/'stats.json',dict(start=start,end=now(),seconds=time.perf_counter()-t,lock=lh,draws=5000,receipts=hashes([s+'_score.json' for s in active_sites]),tables=hashes(files),summary=summary,original='BLOCKED_UNQUALIFIED_CLOCK',supplement='NOT_ADMITTED' if reasons else 'REQUIRES_FURTHER_REVIEW',reasons=reasons))
 print(summary,reasons,flush=True)
if __name__=='__main__':run()
