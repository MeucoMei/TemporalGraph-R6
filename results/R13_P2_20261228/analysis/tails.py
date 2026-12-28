"""Second implementation for the two tail counts and intervals for all 56 comparisons.
Reads only private ordered source summaries and aggregate results. No model inputs."""
from pathlib import Path
import csv,numpy as np,hashlib,json,time,os
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(f):return json.loads(Path(f).read_bytes())
def run():
    assert __debug__ and not list(Path('/dev').glob('nvidia*')) and os.environ['CUDA_VISIBLE_DEVICES']==''
    start=time.monotonic()
    c=load('/agg/completion.json')
    records=[]
    for fam,b,nn in [('R10',100,20),('R13C',32,12),('P2',32,24)]:
        tn='screen.json' if fam=='P2' else 'legacy.json'
        assert sha('/agg/'+tn)==c['files'][tn]
        a=[r for r in load('/agg/'+tn) if r.get('family','P2')==fam]
        path='/summary/'+fam+'_cluster_PRIVATE.npz'
        assert sha(path)==(c['p2']['cluster_sha256'] if fam=='P2' else c['legacy']['cluster_files_sha256'][fam])
        rng=np.random.default_rng(9831)
        assert len(a)==nn
        with np.load(path,allow_pickle=False) as z:
            for j,r in enumerate(a):
                if fam!='R10':rng=np.random.default_rng(9831)
                n=z['n'+str(j)];s=z['s'+str(j)]
                g=len(n)
                assert s.shape==(3,g) and g==r.get('n_sources',r.get('n_clusters')) and n.sum()==(45284 if r['dataset']=='sx-askubuntu' else 77512)
                orig=s.sum(1)/n.sum()
                err=max(abs(r['theta']-orig.mean()),np.max(abs(np.array(r['seed_effects'])-orig)))
                v=[];w=[]
                for i in range(0,2000,b):
                    size=min(b,2000-i)
                    ix=rng.integers(0,g,(size,g))
                    kk=rng.integers(0,3,(size,3))
                    mul=np.bincount((ix+g*np.arange(size)[:,None]).ravel(),minlength=size*g).reshape(size,g)
                    means=mul@s.T/(mul@n)[:,None]
                    v.extend(means.mean(1));w.extend(means[np.arange(size)[:,None],kk].mean(1))
                for arr,key in [(v,'source_ci'),(w,'cross_ci')]:
                    err=max(err,np.max(abs(np.quantile(arr,[.025,.975],method='linear')-np.array(r[key]))))
                neg=sum(x<=0 for x in v);pos=sum(x>=0 for x in v);ties=sum(x==0 for x in v)
                tail=min(1.,2*(1+min(neg,pos))/2001)
                assert err<1e-10 and abs(tail-r['p_source'])<1e-12 and neg+pos==2000+ties
                records.append(dict(family=fam,index=j,dataset=r['dataset'],pool=r['pool'],pair=r['pair'],draws=2000,le0=neg,ge0=pos,eq0=ties,p_source=tail,max_abs_error=err))
        print(fam,nn,'OK',round(time.monotonic()-start,3),flush=True)
    with open('/out/tails.csv','x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
    print('PASS',len(records),'max_error',max(r['max_abs_error'] for r in records),'wall',time.monotonic()-start,'numpy',np.__version__)
if __name__=='__main__':run()
