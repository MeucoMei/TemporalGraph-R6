from train import *
from scipy.special import logsumexp
metric_names=['logp','mrr','hit1','hit3','hit10']
def binding():
 files=src+['tests.json','score.py','stats.py','rh_fit.json','ce_fit.json']
 models={}
 for s in active_sites:
  r=read(R/(s+'_fit.json'))
  assert r['tests']==tested() and r['params']==params and r['rounds']==50
  assert set(r['models'])=={s+'_'+p+'_'+k+'.txt' for k in methods for p in pools}
  models.update(r['models'])
 assert len(models)==24
 for f,h in models.items():assert hashf(P/f)==h
 return dict(registration='de7732e4a9fe6cd3957e0076384afd3c8f2c2e4e',supplement='2df3bf091dc0c0739b77b23d78b277d091c6e4c7',source=hashes(files),models=models)
def locked():
 l=read(R/'lock.json');assert l['binding']==binding()
 return hashf(R/'lock.json')
def metric(y):
 above=(y>y[:,:1]).sum(1);ties=(y==y[:,:1]).sum(1)
 h=np.r_[0,np.cumsum(1/np.arange(1,21))]
 return np.column_stack([y[:,0]-logsumexp(y,axis=1),(h[above+ties]-h[above])/ties]+[np.clip((k-above)/ties,0.,1.) for k in (1,3,10)])
def score(s):
 lh=locked();start=now();tic=time.perf_counter();tests={};out={};times={}
 assert not (R/(s+'_score.json')).exists()
 for p,(meta,ids,x,perm),rec in sample(s,False):
  assert rec['prefix']==read(R/(s+'_fit.json'))['sample'][p]['prefix']
  tests[p]=rec;f=P/(s+'_'+p+'_out.npz')
  assert not f.exists()
  scores=[]
  for k in methods:
   t=time.perf_counter()
   model=gb.Booster(model_file=str(P/(s+'_'+p+'_'+k+'.txt')))
   sc=model.predict(design(x,perm,k),raw_score=True,num_threads=1).reshape(-1,20)
   times[p+'_'+k]=time.perf_counter()-t
   scores.append(sc)
  scores.append(-x[:,:,20])
  y=np.stack([metric(a) for a in scores])
  assert y.shape==(7,len(meta),5) and np.isfinite(y).all() and locked()==lh
  np.savez(f,meta=meta,ids=ids,scores=scores,metrics=y,age=x[:,:,20],role=x[:,:,127:131],waiting=x[:,:,131:])
  out[p]=hashf(f)
  print(now(),s,p,rec['n'],flush=True)
 save(R/(s+'_score.json'),dict(site=s,start=start,end=now(),seconds=time.perf_counter()-tic,lock=lh,model_seconds=times,sample=tests,outputs=out))
if __name__=='__main__':
 if sys.argv[1]=='lock':
  b=binding();save(R/'lock.json',dict(binding=b,time=now()))
  print('lock',locked())
 else:score(sys.argv[1])
