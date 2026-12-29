"""Numerically recheck paired estimates with a second implementation of the weighted means."""
from stats import *
def rerun():
 t=time.perf_counter();start=now()
 with (R/'contrasts.csv').open() as file:rows=list(csv.DictReader(file))
 ds={'primary':[],'secondary':[]};err=[];pe=[]
 for idx,s in enumerate(active_sites):
  data=[readout(s,p) for p in pools]
  allkeys=np.vstack([m for m,*_ in data])
  js=[]
  for i in (0,1):
   lab=sorted(set(allkeys[:,i]));mapping=dict(zip(lab,range(len(lab))));js.append([mapping[x] for x in allkeys[:,i]])
  js.append([int(20*((v-dt(9))/(dt(13)-dt(9)))) for v in allkeys[:,2]])
  nf=len(data[0][0]);r=np.random.Generator(np.random.PCG64(14401+idx))
  diffs=[];rr=[]
  for p,(_,y,*_) in zip(pools,data):
   ls=[x for x in rows if x['site']==s and x['pool']==p]
   rr.append(ls)
   diffs.append(np.array([y[methods.index(d['left']),:,metric_names.index(d['metric'])]-y[methods.index(d['right']),:,metric_names.index(d['metric'])] for d in ls]))
  ans=[[],[]]
  for a in range(0,5000,32):
   count=min(5000-a,32)
   weights=np.ones((count,len(allkeys)))
   for k,n in zip(js,[max(js[0])+1,max(js[1])+1,20]):
    weights*=np.take(r.standard_exponential((count,n)),k,axis=1)
   for j,ws in enumerate(np.split(weights,[nf],axis=1)):
    ans[j].append(diffs[j]@(ws/ws.sum(axis=1)[:,None]).T)
  for ls,z in zip(rr,ans):
   for row,vals in zip(ls,np.hstack(z)):
    d=vals-float(row['estimate']);sigma=float(np.std(d,ddof=1))
    err.append(abs(sigma-float(row['sd'])))
    if float(row['sd'])>0:
     ds[row['family']].append(abs(d)/sigma)
     p=(1+int(sum(abs(d)>=abs(float(row['estimate'])))))/5001
     pe.append(abs(p-float(row['p'])))
 st=read(R/'stats.json');crit={f:float(np.percentile(np.amax(np.vstack(v),axis=0),95)) for f,v in ds.items()}
 assert all(abs(crit[f]-st['summary'][f]['critical'])<1e-9 for f in crit) and max(err)<1e-10 and max(pe)==0
 save(R/'reweight.json',dict(start=start,end=now(),seconds=time.perf_counter()-t,code=hashf(R/'reweight.py'),study=hashf(R/'stats.json'),n=len(err),max_sd_error=max(err),max_p_error=max(pe),critical=crit,status='PASS'))
 print(crit,max(err),max(pe))
if __name__=='__main__':rerun()
