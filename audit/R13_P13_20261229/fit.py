from design import *
import lightgbm as gb
from scipy.special import expit
import gc
names=['C','CO','CV','F','S']
params=dict(objective='binary',learning_rate=.08,num_leaves=15,min_data_in_leaf=50,seed=1110,num_threads=1,deterministic=True,force_col_wise=True,verbosity=-1)
def make(x,idx,perm,m):
 if m=='C':return np.ascontiguousarray(x[:,:len(controls)])
 if m=='CO':return np.ascontiguousarray(x[:,:len(controls)+len(O)])
 if m=='CV':return np.column_stack([x[:,:len(controls)],x[:,-len(V):]])
 if m=='F':return x
 assert m=='S'
 return np.column_stack([x[:,:len(controls)],x[perm,len(controls):]])
def order(x,d):return np.random.default_rng(13000+d+3).permutation(len(x))
def train():
 start=now();tic=time.perf_counter();receipt=require('rows_train')
 assert receipt['features']==cols and read(R/'tests.json')['status']=='PASS'
 x=np.empty((sum(receipt['days']),len(cols)),np.float32)
 y=np.empty(len(x),np.int8);p=np.empty(len(x),np.int64)
 i=0
 for d,n in enumerate(receipt['days'],8):
  with np.load(Q/f'day{d:02d}.npz') as f:
   x[i:i+n]=f['x'];y[i:i+n]=f['y'];p[i:i+n]=order(f['x'],d)+i
  i+=n
 assert i==len(x) and d==21 and np.unique(y).size==2
 print('training',i,now(),flush=True)
 models=[];cost={}
 for m in names:
  t=time.perf_counter();z=make(x,None,p,m)
  fname=m+'.txt'
  assert not (Q/fname).exists()
  model=gb.train(params,gb.Dataset(z,label=y),num_boost_round=50)
  assert model.num_trees()==50
  model.save_model(str(Q/fname));models.append(fname)
  cost[m]=time.perf_counter()-t
  print(m,z.shape,cost[m],now(),flush=True);del model,z;gc.collect()
 rec(start,tic,'fits',['fit.py','design.py','rows_train.json','tests.json'],models,lightgbm=gb.__version__,parameters=params,n=len(y),positive=int(y.sum()),timing=cost)
if __name__=='__main__':train()
