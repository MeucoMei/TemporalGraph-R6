from evaluate import *
from scipy.stats import rankdata
def ranking(y,p):
 n=y.sum()
 assert 0<n<len(y)
 auc=float((rankdata(p)[y==1].sum()-n*(n+1)/2)/(n*(len(y)-n)))
 ix=np.argsort(-p,kind='stable');idx=np.r_[np.where(np.diff(p[ix]))[0],len(y)-1]
 tp=y[ix].cumsum()[idx]
 ap=float(np.sum(np.diff(np.r_[0,tp])*tp/(idx+1))/n)
 return auc,ap
def summary(y,p,mask,k):
 y=y[mask];p=p[mask]
 return dict(group=k,n=len(y),positive=int(y.sum()),rate=float(np.mean(y)) if len(y) else None,expected=float(p.mean()) if len(y) else None)
def diffs(meta,y,p):
 y=y[:,None].astype(float)
 loss=-(y*np.log(p)+(1-y)*np.log1p(-p))
 err=(p-y)**2
 ix=names.index('F');labels=[];cols=[]
 for m in ['C','CO','CV','S']:
  for k,M in [('logloss',loss),('brier',err)]:
   labels.append((m,k));cols.append(M[:,names.index(m)]-M[:,ix])
 return labels,np.column_stack(cols),loss,err
def cluster(x,meta):
 # collapse repeated sender-author-days before applying shared weights
 uniq,inverse,n=np.unique(meta,axis=0,return_inverse=True,return_counts=True)
 mat=np.column_stack([n]+[np.bincount(inverse,weights=c) for c in x.T])
 u,a,d=[np.unique(i,return_inverse=True)[1] for i in uniq.T]
 assert d.max()==6
 return mat,u,a,d
def boot(m,u,a,d):
 rng=np.random.default_rng(13131);out=np.zeros((5000,8))
 for i in range(0,5000,16):
  n=min(16,5000-i)
  w=rng.exponential(size=(n,u.max()+1))[:,u]
  w*=rng.exponential(size=(n,a.max()+1))[:,a]
  w*=rng.exponential(size=(n,7))[:,d]
  agg=w@m
  out[i:i+n]=agg[:,1:]/agg[:,:1]
  if i%800==0:print('bootstrap',i,now(),flush=True)
 return out
def sensitivity(x,meta):
 def avg(g):
  ix=np.unique(g,return_inverse=True)[1]
  ns=np.bincount(ix)
  return [np.mean(np.bincount(ix,weights=c)/ns) for c in x.T]
 z=np.stack([x[meta[:,2]!=k].mean(0) for k in range(22,29)])
 return avg(meta[:,0]),avg(meta[:,1]),z.min(0),z.max(0)
def fit_stats():
 st=now();tic=time.perf_counter();assert require('evaluation')['lock']==locked()
 with np.load(Q/'out.npz') as f:
  y,p=f['y'],f['prob'];flags=f['viewed'],f['shown'];clean=f['clean']==1
  meta=np.column_stack([f['id'],f['day'].astype(np.int64)])
  add,drop=f['audit'].T
 assert y.sum()>0 and (y==0).any()
 audit=dict(missing_counts=int(sum((add<0)|(drop<0))),state_count_mismatch=int(np.sum((add>=0)&(drop>=0)&(y!=add-drop))),positive_without_add=int(np.sum((y==1)&(add==0))),unfollow_in_session=int(np.sum(drop>0)))
 labels,x,loss,err=diffs(meta,y,p)
 perf=[];groups=[]
 for i,model in enumerate(names):
  auc,ap=ranking(y,p[:,i])
  perf.append(dict(model=model,n=len(y),positive=int(y.sum()),base_rate=float(y.mean()),logloss=loss[:,i].mean(),brier=err[:,i].mean(),roc_auc=auc,average_precision=ap,mean_p=p[:,i].mean()))
 for v in (0,1):
  for b in (0,1):
   groups.append(summary(y,p[:,3],(flags[0]==v)&(flags[1]==b),f'view{v}_miss{b}'))
 groups.append(summary(y,p[:,3],clean,'no_prior_observed_follow'))
 for j in range(22,29):groups.append(summary(y,p[:,3],meta[:,2]==j,'March'+str(j+3)))
 su,sa,lo,hi=sensitivity(x,meta)
 mat,u,a,d=cluster(x,meta);draws=boot(mat,u,a,d)
 mu=x.mean(0);center=draws-mu;sd=draws.std(axis=0,ddof=1)
 sd[np.ptp(x,axis=0)==0]=0
 crit=float(np.quantile(np.max(np.abs(center)/np.where(sd>0,sd,np.inf),axis=1),.95,method='linear'))
 pv=(1+np.sum(abs(center)>=abs(mu),axis=0))/5001;pv[sd==0]=1
 ix=np.argsort(pv);adj=np.empty(8);adj[ix]=np.minimum(1,np.maximum.accumulate(pv[ix]*np.arange(8,0,-1)))
 out=[]
 for j,(m,k) in enumerate(labels):
  l=mu[j]-crit*sd[j];h=mu[j]+crit*sd[j]
  out.append(dict(control=m,full='F',metric=k,gain=mu[j],sd=sd[j],sim_lower=l,sim_upper=h,p=pv[j],p_holm=adj[j],passed=int(l>0 and adj[j]<.05 and sd[j]>0),equal_user=su[j],equal_author=sa[j],delete_min=lo[j],delete_max=hi[j],no_prior_gain=x[clean,j].mean() if clean.any() else None))
 files=['metrics.csv','groups.csv','tests.csv']
 for f,rows in zip(files,[perf,groups,out]):table(f,rows)
 passed=sum(z['passed'] for z in out)
 dump(R/'stats.json',dict(start=st,end=now(),seconds=time.perf_counter()-tic,lock=locked(),source=hashes(['evaluation.json','stats.py']+files),users=int(u.max()+1),authors=int(a.max()+1),days=int(d.max()+1),clusters=len(mat),rows=len(y),audit=audit,draws=len(draws),critical=crit,passed=passed,supplement='CONSISTENT_INCREMENT' if passed==8 else 'NOT_ESTABLISHED',strict='DATA_BLOCKED'))
 print('done',passed,len(y),int(y.sum()),now())
if __name__=='__main__':fit_stats()
