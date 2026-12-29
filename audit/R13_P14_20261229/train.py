from risk import *
from selftest import check
import lightgbm as gb
params=dict(objective='binary',learning_rate=.08,num_leaves=15,min_data_in_leaf=50,seed=1110,num_threads=1,deterministic=True,force_col_wise=True,verbosity=-1)
src=['protocol.md','supplement.md','inputs.json','centos.json','archive.py','archive_ce.py','features.py','state.py','risk.py','train.py','selftest.py','rh_archive.json','ce_archive.json','clock.json']
def tested():
 r=read(R/'tests.json')
 assert r['source']==hashes(src) and r['pass']==check()
 return hashf(R/'tests.json')
def test():
 assert hashf(R/'protocol.md')=='659d20cc65445cb04facfe07738eaeecb0053c1e7a2e38e3fd6f7d1a9d3cab9a'
 assert hashf(R/'inputs.json')=='3cf97085dbcc76d1ea6e4a6944670425e77f569809d0961d12804747b36b504e'
 assert hashf(R/'centos.json')=='1d0cf7d98ae585185c40aa950264da0532cefb3c30a6698d4fa804a86cb27cf5'
 counts={}
 for s in active_sites:
  z,x,q=read_input(s)
  assert (z[:,0]<dt(3)).sum()==read(R/(s+'_archive.json'))['counts']['warm']
  assert x.shape==(len(z),64) and np.all(np.isfinite(x)) and np.all((z[:,8]==0)|(z[:,8]==1))
  counts[s]=len(z)
 save(R/'tests.json',{'time':now(),'source':hashes(src),'pass':check(),'n':counts})
def train(s):
 start=now();tic=time.perf_counter();pre=tested()
 res={};models={};times={}
 for pool,(meta,ids,x,perm),rec in sample(s,True):
  print(now(),s,pool,rec['n'],'sets',flush=True)
  res[pool]=rec
  y=np.tile(np.eye(1,20).ravel(),len(meta))
  for m in methods:
   t=time.perf_counter();f=P/(s+'_'+pool+'_'+m+'.txt')
   assert not f.exists()
   X=design(x,perm,m)
   bst=gb.train(params,gb.Dataset(X,label=y),num_boost_round=50)
   assert bst.num_trees()==50 and bst.num_feature()==X.shape[1]
   bst.save_model(str(f));models[f.name]=hashf(f);times[f.name]=time.perf_counter()-t
   del bst,X
   print(now(),f.name,round(times[f.name],3),flush=True)
 assert tested()==pre
 save(R/(s+'_fit.json'),dict(site=s,start=start,end=now(),seconds=time.perf_counter()-tic,tests=pre,params=params,rounds=50,models=models,fit_seconds=times,sample=res,lightgbm=gb.__version__,cpu=platform.machine()))
if __name__=='__main__':
 if sys.argv[1]=='check':test()
 else:
  for s in active_sites:
   if sys.argv[1] in ('fit',s):train(s)
