from features import *
import lightgbm as gb
methods=['G','C','F','noN','noD','noX','S']
blocks={'N':(67,71),'D':(71,78),'X':(78,83)}
params=dict(objective='binary',learning_rate=.08,num_leaves=15,min_data_in_leaf=50,seed=1110,num_threads=1,deterministic=True,force_col_wise=True,verbosity=-1)
def design(data,pl,m):
 x=data.reshape(-1,83)
 if m=='G':return x[:,:40].copy()
 if m=='C':return x[:,:67].copy()
 if m=='F':return x.copy()
 if m=='S':return np.column_stack((x[:,:67],pl.reshape(-1,16)))
 a,b=blocks[m[-1]]
 return np.column_stack((x[:,:a],x[:,b:]))
def source(s):return hashes(['inputs.json','protocol.md','erratum.md','archive.py','features.py','selftest.py','tests.json','probe.py',s+'_archive.json'])
def train(s):
 tic=time.perf_counter();start=now();test=read(R/'tests.json')
 assert test['status']=='PASS' and test['source']==hashes(test['source'])
 code=source(s)
 (meta,cand,data,pl),rec=sample(s,'fit')
 assert meta[:,2].max()<dt(9) and meta[:,2].min()>=dt(3)
 assert (meta[:,1]==cand[:,0]).all()
 print(s,'fit risk sets',len(meta),now(),flush=True)
 y=np.tile(np.eye(1,20).ravel(),len(meta));models={};times={}
 for m in methods:
  a=time.perf_counter()
  x=design(data,pl,m);f=P/(s+'_'+m+'.txt');assert not f.exists()
  bst=gb.train(params,gb.Dataset(x,label=y),num_boost_round=50)
  assert bst.num_trees()==50
  bst.save_model(str(f));models[f.name]=hashf(f);times[m]=time.perf_counter()-a
  del bst,x
  print(s,m,now(),flush=True)
 assert source(s)==code
 save(R/(s+'_fit.json'),dict(site=s,start=start,end=now(),seconds=time.perf_counter()-tic,code=code,lightgbm=gb.__version__,params=params,sample=rec,models=models,fit_seconds=times))
if __name__=='__main__':
 for site in sites:train(site)
