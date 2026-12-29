"""Standard binary probes for the registered mechanism audit only."""
from events import *
import lightgbm as gb
import gc,platform
methods=['E','C','T','S']
params=dict(objective='binary',learning_rate=.08,num_leaves=15,min_data_in_leaf=50,
            seed=1110,num_threads=1,deterministic=True,force_col_wise=True,verbosity=-1)
def design(X,g,k):
    if k in 'EC':return X[:,:30 if k=='E' else 50]
    a=X[:,:51].copy();a[:,50]=g[0 if k=='T' else 1]
    return a
def base():
    return dict(start=now(),python=platform.python_version(),numpy=np.__version__,lightgbm=gb.__version__,
                code=hashes(['probe.py','events.py','protocol.md','inputs.json']),parameters=params)
def train(site):
    r=base();start=time.perf_counter();r['models']={};r['timing']={}
    dest=R/(site+'_fit.json')
    assert not dest.exists() and not (R/'lock.json').exists()
    X,meta,_,r['stream']=extract(site,0)
    g=signals(X,sites.index(site),0);r['train_signal_sha']=sha(memoryview(g))
    y=np.zeros(len(X),np.int32);y[::20]=1
    for k in methods:
        before=time.perf_counter()
        name=site+'_'+k+'.txt';file=P/name
        assert not file.exists()
        d=gb.Dataset(design(X,g,k),label=y)
        fit=gb.train(params,d,num_boost_round=50)
        assert fit.num_trees()==50
        fit.save_model(str(file));r['models'][name]=hashf(file)
        del fit,d
        gc.collect()
        r['timing'][k]=time.perf_counter()-before
    r.update(seconds=time.perf_counter()-start,end=now());save(dest,r)
    print('FIT',site,len(meta),r['stream']['counts'],r['stream']['skips'],round(r['seconds'],3),now(),flush=True)
if __name__=='__main__':train(sys.argv[1])
