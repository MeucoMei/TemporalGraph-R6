"""Document and test archived bootstrap arithmetic from sufficient statistics.

Input, if available in an approved environment: one NPZ for ONE family.
For row i (zero-based in source/contrasts.csv or source/paired.csv):
    n{i}  integer counts for G senders in original sorted sender order
    s{i}  float64 sums (3, G) of paired effects per seed and sender
Use RR_X - 0.98*RR_Y for ordinary and RR_X - RR_Y for difficult,
then sum per sender in original query order. No private input is included.
Requires NumPy. NumPy 1.26.4 was recorded for the original workflows.
This is documentation and an independent implementation, not an amended test.
"""
from pathlib import Path
import numpy as np, csv, json, argparse
def bootstrap(sums,counts,rng,step,draws=2000):
    g=counts.size
    if (sums.shape!=(3,g) or counts.shape!=(g,) or not np.all(counts>0)
        or not np.isfinite(sums).all() or counts.dtype.kind not in 'iu'
        or np.any(np.abs(sums)>counts[None,:]+1e-8)):raise ValueError("Incorrect cluster statistics")
    boot=[];cross=[]
    base=sums.mean(axis=0)
    for start in range(0,draws,step):
        b=min(step,draws-start)
        idx=rng.integers(0,g,size=(b,g))
        den=counts[idx].sum(axis=1)
        si=rng.integers(0,3,size=(b,3))
        if step==100:
            boot.extend(base[idx].sum(1)/den)
            weights=np.stack([(si==k).mean(1) for k in range(3)],axis=1)
            cross.extend((weights*np.stack([x[idx].sum(1) for x in sums],axis=1)).sum(1)/den)
        else:
            z=sums[:,idx].sum(axis=2).T/den[:,None]
            boot.extend(z.mean(1))
            cross.extend(np.take_along_axis(z,si,axis=1).mean(1))
    a,c=np.array(boot),np.array(cross)
    p=min(1.,2*(1+min(np.sum(a<=0),np.sum(a>=0)))/(draws+1))
    return np.quantile(a,[.025,.975]),np.quantile(c,[.025,.975]),p
def self_check():
    # Small artificial sender groups, independent slow direct enumeration of each draw.
    n=np.array([1,2,5,7])
    y=np.array([[.3,-.6,1,3],[-.5,.45,-2,.1],[.1,-.6,2.3,1.]])
    for step in [100,32]:
        expected=[];cross=[]
        rng=np.random.default_rng(9831)
        for i in range(0,2000,step):
            b=min(2000-i,step)
            js=rng.integers(0,4,(b,4))
            ks=rng.integers(0,3,(b,3))
            for j,k in zip(js,ks):
                den=3*sum(n[u] for u in j)
                expected.append(sum(y[a,u] for u in j for a in (0,1,2))/den)
                cross.append(sum(y[a,u] for u in j for a in k)/den)
        a,c,p=bootstrap(y,n,np.random.default_rng(9831),step)
        np.testing.assert_allclose(a,np.quantile(expected,[.025,.975]),rtol=0,atol=1e-14)
        np.testing.assert_allclose(c,np.quantile(cross,[.025,.975]),rtol=0,atol=1e-14)
        v=np.asarray(expected)
        assert abs(p-min(1,2*(1+min(sum(v<=0),sum(v>=0)))/2001))<1e-14
        print("Synthetic check only. Batch",step,"passed. NumPy",np.__version__)
def compare(family,path):
    if not __debug__:raise RuntimeError("Assertions required")
    table='contrasts.csv' if family=='R10' else 'paired.csv'
    rows=list(csv.DictReader((Path(__file__).parent/'source'/table).open(encoding='utf8')))
    rng=np.random.default_rng(9831)
    with np.load(path,allow_pickle=False) as data:
        for i,r in enumerate(rows):
            ns,ss=data['n'+str(i)],data['s'+str(i)]
            assert len(ns)==int(r.get('source_clusters',r.get('clusters')))
            assert ns.sum()==(45284 if r['dataset']=='sx-askubuntu' else 77512)
            np.testing.assert_allclose(ss.sum(1)/ns.sum(),json.loads(r['seed_effects']),atol=1e-10,rtol=0)
            if family=='R13C':rng=np.random.default_rng(9831)
            a,c,p=bootstrap(ss,ns,rng,100 if family=='R10' else 32)
            for x,y in [(a,'source_ci'),(c,'cross_ci')]:
                np.testing.assert_allclose(x,json.loads(r[y]),atol=1e-10,rtol=0)
            assert abs(p-float(r['p_source']))<1e-12
    print(family,len(rows),"resampling comparisons match. Original record linkage still requires query-level checks.")
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--family',choices=['R10','R13C'])
    ap.add_argument('--summaries')
    args=ap.parse_args()
    if bool(args.family)!=bool(args.summaries):ap.error("Supply both --family and --summaries")
    if args.family:compare(args.family,args.summaries)
    else:self_check()
