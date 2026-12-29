from fit import *
def bind():
 for f in ['sessions','shows','tests','rows_train','fits']:require(f)
 assert read(R/'gate.json')['status']=='DATA_BLOCKED'
 assert read(R/'fits.json')['parameters']==params
 assert set(read(R/'fits.json')['files'])=={k+'.txt' for k in names}
 return dict(registration='44ed57624e1092d6089a5731a28fc7e9b729e3cd',files=hashes(['gate.json','m3.json','protocol.md','supplement.md','common.py','shows.json','sessions.json','rows_train.json','fits.json','tests.json','evaluate.py','fit.py','stats.py','recheck.py','design.py']))
def locked():
 assert bind()==read(R/'lock.json')['binding']
 return sha(R/'lock.json')
def score():
 start=now();tic=time.perf_counter();h=locked()
 assert read(R/'lock.json')['time']<start
 run('test')
 assert require('rows_test')['features']==cols
 models=[gb.Booster(model_file=str(Q/(m+'.txt'))) for m in names];rows=[]
 for d in range(22,29):
  with np.load(Q/f'day{d:02d}.npz') as f:
   x=f['x'];y=f['y'];meta=f['m'];audit=f['a']
  assert (x[:,5]==d).all()
  perm=order(x,d)
  p=np.column_stack([bst.predict(make(x,None,perm,m),num_threads=1) for m,bst in zip(names,models)])
  assert np.isfinite(p).all()
  p=np.clip(p,1e-9,1-1e-9)
  rows.append((meta[:,:2].astype('int64'),x[:,5],y,p,(x[:,cols.index('p_recent')]>0).astype('int8'),(x[:,cols.index('p_miss')]>0).astype('int8'),((x[:,cols.index('p_known')]+x[:,cols.index('p_converted')])==0).astype('int8'),audit))
 arrays={k:np.concatenate(a) for k,a in zip(['id','day','y','prob','viewed','shown','clean','audit'],zip(*rows))}
 assert locked()==h and not (Q/'out.npz').exists()
 np.savez(Q/'out.npz',**arrays)
 rec(start,tic,'evaluation',['lock.json','rows_test.json','evaluate.py'],['out.npz'],models=names,n=len(arrays['y']),lock=h)
if __name__=='__main__':
 if sys.argv[1]=='lock':dump(R/'lock.json',dict(binding=bind(),time=now()))
 elif sys.argv[1]=='test':score()
