#!/usr/bin/env python3
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='2'
import argparse,hashlib,json,zipfile,time
from pathlib import Path
import numpy as np,pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
PINS={'Wikipedia':('316beed120ff17518c07cc511504b700ba863b4e7e123829d8ce20e253c8d618','70ae9e8bb1e0c9dcd3ae77100383b1998f2c862b15ef4dbd54928453e6b424c7',[110232,23621,23621]),'LastFM':('ae7ed620795d178941a0dba8e638ce77b132551ddeed0aaca8e5255b39f48318','196a0076709289cacd2238109d4348463b61ac64aa319d126daca916bd16cf96',[905172,193965,193966])}
FEATURES=['log_count','log_count_sq','log_count_cube','count_x_calendar','recent1d','recent30d','trend','source_recent_x_target_recent','source_trend_x_target_trend','abs_recent_diff','target_log_age','target_log_age_sq']
ARMS={'C':[0,1,2,3],'C1':[0,1,2,3,4],'CT':list(range(7)),'CTS':list(range(10)),'CA':[0,1,2,3,10,11],'CAT':list(range(7))+[10,11],'CATS':list(range(12))}
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,x):Path(p).write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False,default=lambda a:a.item())+'\n')
def load(a):
 vq=None
 if a.r6_root:
  eh,vh,splits=PINS[a.dataset];folder=Path(a.r6_root)/'protocol/r6_candidates'/a.dataset;p=folder/'all_positive_events.npz';assert sha(p)==eh
  with np.load(p,allow_pickle=False) as z:s,d,t,sp=[z[k] for k in ('src','dst','timestamp','split')]
  assert np.array_equal(sp,np.repeat(np.arange(3),splits));n,v=np.cumsum(splits)[:2];vp=folder/'validation_candidates.npz';assert sha(vp)==vh
  with np.load(vp,allow_pickle=False) as z:vq=z['event_index'].copy()
  meta={'source':str(p),'sha256':sha(p),'r6_validation_sha256':vh}
 elif a.dataset=='Wikipedia':
  p=Path(a.data);rows=[]
  with zipfile.ZipFile(p) as z,z.open('wikipedia.csv') as f:
   assert f.readline().startswith(b'user_id,item_id,timestamp,state_label')
   for line in f:
    u,w,t,l,_=line.split(b',',4);rows.append((int(u),int(w),float(t),float(l)))
  x=np.asarray(rows);del rows;u=np.unique(x[:,0]);w=np.unique(x[:,1]);assert (len(x),len(u),len(w))==(157474,8227,1000)
  s=np.searchsorted(u,x[:,0])+1;d=np.searchsorted(w,x[:,1])+1+len(u);t=x[:,2];fr=pd.DataFrame({'u':s,'i':d,'ts':t,'label':x[:,3],'idx':np.arange(1,len(x)+1)})
  h=hashlib.sha256(fr.to_csv(index=True).encode().replace(b'\n',b'\r\n')).hexdigest();assert h=='291b44d59abe3d28c744ba6ae74d246699dc5fee334028d8140a28a13103eecf';n,v=np.searchsorted(t,np.quantile(t,[.7,.85]),side='right');assert [n,v]==[110232,133853];meta={'source':str(p),'sha256':sha(p),'reconstructed_r6_csv_sha256':h}
 else:
  p=Path(a.data);fr=pd.read_csv(p,usecols=['u','i','ts']);s,d,t=[fr[k].to_numpy() for k in ('u','i','ts')];n,v=np.searchsorted(t,np.quantile(t,[.7,.85]),side='right');meta={'source':str(p),'sha256':sha(p)}
 assert np.all(np.diff(t)>=0) and t[n-1]<t[n] and t[v-1]<t[v];meta.update(split_counts=[int(n),int(v-n),int(len(t)-v)],train_end_seconds=float(t[n-1]),val_end_seconds=float(t[v-1]));s=np.unique(s[:v],return_inverse=True)[1];d=np.unique(d[:v],return_inverse=True)[1];t=np.asarray(t[:v],dtype=float);return s,d,t,int(n),meta,vq
class History:
 def __init__(self,s,d,t):
  self.s=s;self.d=d;self.t=t;self.ns=s.max()+1;self.nd=d.max()+1;self.first_s=np.full(self.ns,np.inf);self.first_d=np.full(self.nd,np.inf);np.minimum.at(self.first_s,s,t);np.minimum.at(self.first_d,d,t);_,first=np.unique(s*self.nd+d,return_index=True);self.q=np.sort(first[(self.first_s[s[first]]<t[first])&(self.first_d[d[first]]<t[first])]);self.order=np.argsort(s,kind='stable');self.off=np.r_[0,np.cumsum(np.bincount(s,minlength=self.ns))];self.vis=np.arange(self.nd)
 def replay(self,q):
  s,d,t=self.s,self.d,self.t;dc=np.zeros(self.nd,int);dd=dc.copy();dm=dc.copy();sd=np.zeros(self.ns,int);sm=sd.copy();head=day=month=0
  for k in q:
   u=s[k];w=d[k];now=t[k];i=np.searchsorted(t,now,'left');j=np.searchsorted(t,now,'right');dh=np.searchsorted(t,now-86400,'left');mh=np.searchsorted(t,now-2592000,'left')
   for x,ids in ((dc,d),(dd,d),(dm,d),(sd,s),(sm,s)):np.add.at(x,ids[head:i],1)
   for x,ids,l,r in ((dd,d,day,dh),(sd,s,day,dh),(dm,d,month,mh),(sm,s,month,mh)):np.add.at(x,ids[l:r],-1)
   head,day,month=i,dh,mh;ui=self.order[self.off[u]:self.off[u+1]];excluded=d[ui[:np.searchsorted(ui,j,'left')]];visible=self.vis[dc>0];allowed=visible[~np.isin(visible,excluded)];assert dc[w]>0 and w not in allowed and len(allowed)==len(np.unique(allowed));yield k,u,w,now,allowed,dc,dd,dm,sd[u],sm[u],self.first_d

def feat(now,ids,count,day,month,sd,sm,first):
 den=min(max(now,1.),86400.)/86400.;mon=min(max(now,1.),2592000.)/86400.;a1=day[ids]/den;a30=month[ids]/mon;u1=sd/den;u30=sm/mon;a=np.log1p(a1);b=np.log1p(a30);r=np.log((a1+.05)/(a30+.05));sa=np.log1p(u1);sr=np.log((u1+.05)/(u30+.05));c=np.log1p(count[ids]);age=np.log1p((now-first[ids])/86400.);return np.stack((c,c*c,c*c*c,c*np.log1p(now/86400.),a,b,r,sa*a,sr*r,np.abs(sa-a),age,age*age),axis=-1).astype(np.float32)
def fit(X,cols):
 Z=X[:,:,cols].astype(np.float64);Z-=Z.mean(1,keepdims=True);scale=np.maximum(Z.reshape(-1,len(cols)).std(0),1e-6);Z/=scale;n,k,p=Z.shape;flat=np.ascontiguousarray(Z.reshape(-1,p));pos=Z[:,0,:].mean(0)
 def fn(b):
  z=(flat@b).reshape(n,k);ls=logsumexp(z,axis=1);prob=np.exp(z-ls[:,None]);return np.mean(ls-z[:,0])+.0005*np.dot(b,b),flat.T@prob.ravel()/n-pos+.001*b
 res=minimize(fn,np.zeros(p),jac=True,method='L-BFGS-B',options={'maxiter':150,'ftol':1e-10,'gtol':1e-6});return res.x/scale,{'success':bool(res.success),'status':int(res.status),'iterations':int(res.nit),'objective':float(res.fun),'gradient_inf':float(np.max(np.abs(res.jac))),'message':str(res.message),'coefficients':(res.x/scale).tolist(),'features':[FEATURES[c] for c in cols]}
def evaluate(X,cols,b,exact=None):
 z=np.einsum('qkp,p->qk',X[:,:,cols].astype(np.float64),b,optimize=True);p=z[:,0,None];neg=z[:,1:];tie=np.isclose(p,neg,rtol=1e-12,atol=1e-12);win=(p>neg)&~tie;rank=1+((neg>p)&~tie).sum(1)+.5*tie.sum(1);ex=None
 if exact is not None:
  ec=exact.sum(1);ex=np.divide(((win+.5*tie)*exact).sum(1),ec,out=np.full(len(ec),np.nan),where=ec>0)
 return np.stack([1/rank,(win+.5*tie).mean(1),logsumexp(z,axis=1)-z[:,0]],axis=1),ex

def run(a):
 start=time.monotonic();out=Path(a.out);out.mkdir(parents=True,exist_ok=True);s,d,t,n,meta,vq=load(a);H=History(s,d,t);print(a.dataset,'input',meta,flush=True);train=[];val=[];counts={'train_first':0,'val_first':0,'train_n30_eq_count':0,'val_n30_eq_count':0}
 for k,u,w,now,allowed,dc,dd,dm,sd,sm,first in H.replay(H.q):
  key='train' if k<n else 'val';counts[key+'_first']+=1;counts[key+'_n30_eq_count']+=int(dm[w]==dc[w]);
  if len(allowed)>=100:(train if k<n else val).append(k)
 train=np.asarray(train);val=np.asarray(val);counts.update(train_eligible=len(train),val_eligible=len(val));assert len(train)>100 and len(val)>100
 if vq is not None:counts.update(r6_validation_query_count=len(vq),r6_query_overlap=int(np.intersect1d(vq,val).size))
 val=np.sort(np.random.default_rng(1909).choice(val,8000,replace=False)) if len(val)>8000 else val;trains=[np.sort(np.random.default_rng(np.random.SeedSequence([1909,seed])).choice(train,12000,replace=False)) if len(train)>12000 else train for seed in range(3)];counts.update(val_used=len(val),train_used=[len(z) for z in trains],val_sources=len(np.unique(s[val])))
 dump(out/'input_audit.json',meta|counts|{'protocol_sha256':sha(Path(__file__).parent/'PROTOCOL_CN.md'),'test_scores_read':False,'test_rows_processed':0,'np':np.__version__,'scipy':__import__('scipy').__version__});print(a.dataset,counts,flush=True)
 ng=len(val);results=np.zeros((3,len(ARMS),2,ng,3));exacts=np.full((3,len(ARMS),ng),np.nan);metrics=[];fits=[];redundancy=[]
 for seed,ta in enumerate(trains):
  trmap={k:i for i,k in enumerate(ta)};vmap={k:i for i,k in enumerate(val)};rngs=[np.random.default_rng(np.random.SeedSequence([9311,seed,i])) for i in range(3)];X=np.empty((len(ta),65,len(FEATURES)),np.float32);O=np.empty((ng,101,len(FEATURES)),np.float32);N=np.empty_like(O);exact=np.zeros((ng,100),bool);rd={'seed':seed,'exact_queries':0,'exact_recent_var_queries':0,'uniform_slots':0,'uniform_n30_eq_count':0,'exact_pairs':0};done=[0,0]
  for k,u,w,now,allowed,dc,dd,dm,sd,sm,first in H.replay(np.r_[ta,val]):
   if k<n:
    neg=rngs[0].choice(allowed,64,replace=False);X[trmap[k]]=feat(now,np.r_[w,neg],dc,dd,dm,sd,sm,first);done[0]+=1
   else:
    ix=vmap[k];ord=rngs[1].choice(allowed,100,replace=False);perm=rngs[2].permutation(allowed);near=perm[np.argsort(np.abs(np.log1p(dc[perm])-np.log1p(dc[w])),kind='stable')[:100]];O[ix]=feat(now,np.r_[w,ord],dc,dd,dm,sd,sm,first);N[ix]=feat(now,np.r_[w,near],dc,dd,dm,sd,sm,first);same=allowed[dc[allowed]==dc[w]];exact[ix]=dc[near]==dc[w];rd['exact_queries']+=int(len(same)>0);rd['exact_recent_var_queries']+=int(np.any(dd[same]!=dd[w]));rd['exact_pairs']+=int(exact[ix].sum());rd['uniform_slots']+=len(ord);rd['uniform_n30_eq_count']+=int((dm[ord]==dc[ord]).sum());done[1]+=1
  assert done==[len(ta),ng] and np.isfinite(X).all() and np.isfinite(O).all() and np.isfinite(N).all();redundancy.append(rd)
  for m,(arm,cols) in enumerate(ARMS.items()):
   b,fr=fit(X,cols);fits.append({'seed':seed,'arm':arm,**fr});
   for i,(pool,F) in enumerate((('ordinary',O),('near',N))):
    z,e=evaluate(F,cols,b,exact if i==1 else None);results[seed,m,i]=z;metrics.append({'dataset':a.dataset,'seed':seed,'arm':arm,'pool':pool,'mrr':float(z[:,0].mean()),'auc':float(z[:,1].mean()),'nll':float(z[:,2].mean()),'exact_count_win':float(np.nanmean(e)) if e is not None and np.isfinite(e).any() else None});
    if i==1:exacts[seed,m]=e
   print(a.dataset,seed,arm,fr['success'],fr['iterations'],flush=True)
  del X,O,N
  pd.DataFrame(metrics).to_csv(out/'metrics.csv',index=False);dump(out/'fit_receipts.json',fits)
 dump(out/'redundancy.json',redundancy);np.savez_compressed(out/'query_metrics.npz',event_index=val,source=s[val],metrics=results,exact_count_win=exacts,arms=np.array(list(ARMS)),pools=np.array(['ordinary','near']));dump(out/'execution.json',{'status':'COMPLETE','dataset':a.dataset,'runtime_seconds':time.monotonic()-start,'fits':len(fits),'converged':sum(x['success'] for x in fits),'gpu_used':False,'test_scores_read':False,'test_rows_processed':0})
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--dataset',choices=['Wikipedia','Reddit','LastFM'],required=True);p.add_argument('--data');p.add_argument('--r6-root');p.add_argument('--out',required=True);a=p.parse_args();assert bool(a.data)!=bool(a.r6_root);assert a.dataset!='LastFM' or a.r6_root;assert a.dataset!='Reddit' or a.data;run(a)
