"""Read-only exploratory R6 subgroup analysis using six sealed test_ranks.npz files.
Run on the original R6 host, with --runs pointing to the directory containing
static_degree/seed0/test_ranks.npz and fixed_50pct/seed0/test_ranks.npz.
No training, scoring, or test-driven parameter changes.
"""
from pathlib import Path
import argparse, hashlib, json
import numpy as np
import pandas as pd

# Published R6 test receipt hashes, obtained from the verified GitHub audit.
PINS={
('static_degree',0):'f43e2059cc37e077a4731d7299d1b02ccf7aa4ea134bbd710b72acbe62f8036e',
('static_degree',1):'5e927de7362b73b312f71655ec1c7bb262857ed161bbb1bc499bf868fb6dc059',
('static_degree',2):'3e19efee276c916dd6b05e976af24ca366fa074d0e35898b08e266cb9e0ee947',
('fixed_50pct',0):'3f282396004bf073da4981a5e5baeb558c3676580b60ff960891a362f628cd40',
('fixed_50pct',1):'431cc068200d9449f6737a0711dbc791895b4961831b6753992cd6f9dfc3e338',
('fixed_50pct',2):'7c7dc0a4e014106676bfbbf7e7b92f0f7bc681731b57a7ed43a1b0761a7301d7',
}
GROUPS=('low_abs_trend','mid_abs_trend','high_abs_trend')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def bootstrap(delta,src,seed=123,draws=3000):
    # Same source-node cluster bootstrap as R6 collect_r6.py.
    uniq,codes=np.unique(src,return_inverse=True);counts=np.bincount(codes);sums=np.bincount(codes,weights=delta)
    rng=np.random.default_rng(seed);vals=[]
    for _ in range(draws):
        g=rng.integers(0,len(uniq),size=len(uniq));vals.append(sums[g].sum()/counts[g].sum())
    return summarize(vals,float(np.mean(delta)),len(uniq),len(delta))
def summarize(values,obs,nclusters,nqueries):
    v=np.asarray(values);lo,hi=np.quantile(v,[.025,.975]);p=(1+np.sum(np.abs(v-obs)>=abs(obs)))/(len(v)+1)
    return dict(queries=int(nqueries),source_clusters=int(nclusters),bootstrap_n=len(v),mrr_difference=float(obs),ci95_lower=float(lo),ci95_upper=float(hi),p_value=float(p))
def interaction(delta,src,group,seed=123,draws=3000):
    # Joint cluster resampling of high and low groups preserves their shared sources.
    use=np.isin(group,[GROUPS[0],GROUPS[2]]);d=delta[use];s=src[use];g=group[use];uniq,codes=np.unique(s,return_inverse=True)
    sums=[];counts=[]
    for name in (GROUPS[2],GROUPS[0]):
        m=g==name;sums.append(np.bincount(codes[m],weights=d[m],minlength=len(uniq)));counts.append(np.bincount(codes[m],minlength=len(uniq)))
    obs=sums[0].sum()/counts[0].sum()-sums[1].sum()/counts[1].sum();rng=np.random.default_rng(seed);v=[]
    while len(v)<draws:
        ix=rng.integers(0,len(uniq),size=len(uniq));n=[x[ix].sum() for x in counts]
        if min(n)>0:v.append(sums[0][ix].sum()/n[0]-sums[1][ix].sum()/n[1])
    return summarize(v,float(obs),len(uniq),len(d))
def holm(rows):
    adjusted=0.
    for i,row in enumerate(sorted(rows,key=lambda r:r['p_value'])):
        adjusted=min(1.,max(adjusted,(len(rows)-i)*row['p_value']));row['p_holm']=adjusted

def analyze(runs,groups_file,out):
    frame=pd.read_csv(groups_file).sort_values('event_index').reset_index(drop=True);assert len(frame)==1632 and frame.event_index.is_unique
    idx=frame.event_index.to_numpy();src=frame.src.to_numpy();groups=frame.trend_group.to_numpy();assert set(groups)==set(GROUPS)
    rr={};audit=[]
    for (arm,seed),expected in PINS.items():
        path=runs/arm/f'seed{seed}'/'test_ranks.npz'
        if not path.is_file():raise FileNotFoundError(path)
        observed=sha(path);assert observed==expected,(str(path),observed,expected)
        with np.load(path,allow_pickle=False) as f:
            order=np.argsort(f['event_index']);assert np.array_equal(f['event_index'][order],idx) and np.array_equal(f['src'][order],src),str(path)
            rank=f['ranks'][order];assert rank.shape==(1632,2) and np.all(np.isfinite(rank)&(rank>=1)&(rank<=101))
            rr[arm,seed]=1./rank.astype(np.float64)
        audit.append({'arm':arm,'seed':seed,'sha256':observed,'query_identity':'PASS'})
    static=np.stack([rr['static_degree',s] for s in range(3)]);dynamic=np.stack([rr['fixed_50pct',s] for s in range(3)]);delta=(dynamic-static).mean(axis=0)
    # Compare the reconstructed aggregate to the original published results, then explore all groups.
    assert np.allclose(delta.mean(axis=0),[-.003407084848731756,.008001496084034443],atol=1e-7,rtol=0)
    rows=[];seedrows=[]
    for j,candidate in enumerate(('ordinary','difficult')):
        for group in GROUPS:
            m=groups==group
            rows.append(dict(candidate=candidate,group=group,contrast='dynamic_minus_static',static_mrr=float(static[:,m,j].mean()),dynamic_mrr=float(dynamic[:,m,j].mean()),**bootstrap(delta[m,j],src[m])))
            for seed in range(3):seedrows.append(dict(candidate=candidate,group=group,seed=seed,n=int(m.sum()),static_mrr=float(static[seed,m,j].mean()),dynamic_mrr=float(dynamic[seed,m,j].mean()),mrr_difference=float((dynamic[seed,m,j]-static[seed,m,j]).mean())))
        rows.append(dict(candidate=candidate,group='high_minus_low',contrast='difference_in_differences',static_mrr=None,dynamic_mrr=None,**interaction(delta[:,j],src,groups)))
    holm(rows);out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out/'exploratory_group_statistics.csv',index=False);pd.DataFrame(seedrows).to_csv(out/'exploratory_group_seed_metrics.csv',index=False)
    (out/'rank_group_audit.json').write_text(json.dumps({'status':'EXPLORATORY_ONLY','source_rank_hashes':audit,'group_file_sha256':sha(groups_file),'aggregate_delta':delta.mean(axis=0).tolist(),'holm_family':'6 within-group contrasts + 2 high-minus-low contrasts','test_based_selection_forbidden':True,'retraining':False},indent=2))
    print(pd.DataFrame(rows).to_string(index=False))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runs',type=Path,required=True);p.add_argument('--groups',type=Path,default=Path(__file__).with_name('test_activity_groups.csv'));p.add_argument('--out',type=Path,required=True);a=p.parse_args();analyze(a.runs,a.groups,a.out)

