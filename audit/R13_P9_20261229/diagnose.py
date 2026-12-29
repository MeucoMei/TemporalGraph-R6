"""Post hoc paired diagnostics conditional on the frozen predictions, no additional acceptance tests."""
from history import *
import csv
from stat9 import save
def run():
    assert read(root/'recheck9.json')['status']=='PASS'
    rows=[]
    for j,site in enumerate(sites):
        p=priv/(site+'.npz')
        assert filehash(p)==read(root/'gate9.json')['results'][site]
        with np.load(p,allow_pickle=False) as a:z=dict(a)
        t=z['t'];block=20*(t-t.min())//(t.max()-t.min()+1)
        codes=[np.unique(z[k],return_inverse=True)[1] for k in ['u','v']]+[block]
        on=(z['pred_fallback']==0)
        net=z['net'][:,0]-z['adapt'][:,0]-z['pred_price']
        delta=net-z['pred_net']
        assert np.max(abs(delta[~on]),initial=0)<1e-12 and min(z['pred_net'][on])>0
        Z=np.column_stack((net,delta,z['net'][:,0]-z['adapt'][:,0],z['net'][:,3]-z['adapt'][:,3]))
        r=np.random.default_rng(29091+j)
        samples=[]
        for i in range(0,5000,32):
            b=min(32,5000-i)
            w=np.ones((b,len(t)))
            for a in codes:w*=r.exponential(size=(b,int(a.max()+1)))[:,a]
            w=w[:,on];samples.append(w@Z[on]/w.sum(1,keepdims=True))
        samples=np.vstack(samples)
        for i,name in enumerate(['realised_net','realised_minus_predicted','rr','h10']):
            x=Z[on,i];lo,hi=np.quantile(samples[:,i],[.025,.975])
            keep=[x[block[on]!=k].mean() for k in np.unique(block[on])]
            rows.append(dict(site=site,quantity=name,n=int(on.sum()),sources=len(np.unique(z['u'][on])),targets=len(np.unique(z['v'][on])),time_blocks=len(keep),
                point=x.mean(),percentile_low=lo,percentile_high=hi,delete_min=min(keep),delete_max=max(keep)))
    save('exploratory.csv',rows)
    write(root/'diagnose.json',dict(scope='post hoc, pointwise, no decision',time=stamp(),code=filehash(Path(__file__)),data=filehash(root/'exploratory.csv')))
if __name__=='__main__':run()
