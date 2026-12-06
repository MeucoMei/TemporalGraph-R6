"""Read-only paired ranking statistics with source, seed and crossed uncertainty.
Wiki mode: all signed subgroups, exploratory. External mode: fixed primary mid and interaction contrasts.
Requires six sealed test_ranks.npz and six receipts from a common validation lock.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t
SEEDS=(0,1,2); ARMS=('static_degree','fixed_50pct'); WIKI_HASHES={
'static_degree/0':'f43e2059cc37e077a4731d7299d1b02ccf7aa4ea134bbd710b72acbe62f8036e','static_degree/1':'5e927de7362b73b312f71655ec1c7bb262857ed161bbb1bc499bf868fb6dc059','static_degree/2':'3e19efee276c916dd6b05e976af24ca366fa074d0e35898b08e266cb9e0ee947','fixed_50pct/0':'3f282396004bf073da4981a5e5baeb558c3676580b60ff960891a362f628cd40','fixed_50pct/1':'431cc068200d9449f6737a0711dbc791895b4961831b6753992cd6f9dfc3e338','fixed_50pct/2':'7c7dc0a4e014106676bfbbf7e7b92f0f7bc681731b57a7ed43a1b0761a7301d7'}
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(runs,lock,df,mode):
    lock_hash=sha(lock);obj=json.loads(lock.read_text(encoding='utf-8'));assert obj['status']=='REVIEWED_VALIDATION_LOCK'
    if mode=='wiki':assert lock_hash=='2d7817608f8c9578097f1f75e1c79241c3e09460a0f19260326b35dcb788f542'
    allrr={}; hashes={}
    for arm in ARMS:
        for seed in SEEDS:
            p=runs/arm/f'seed{seed}';f=p/'test_ranks.npz';receipt=json.loads((p/'test_receipt.json').read_text(encoding='utf-8'));h=sha(f)
            assert receipt['status']=='FORMAL_TEST_COMPLETE' and receipt['method']==arm and receipt['seed']==seed
            assert receipt['validation_lock_sha256']==lock_hash and receipt['ranks_sha256']==h
            assert obj['methods'][arm][str(seed)]['checkpoint_sha256']==receipt['checkpoint_sha256'];assert sha(p/'best.pt')==receipt['checkpoint_sha256']
            if mode=='wiki':assert h==WIKI_HASHES[f'{arm}/{seed}']
            with np.load(f,allow_pickle=False) as a:
                assert np.array_equal(df.event_index,a['event_index']) and np.array_equal(df.src,a['src']); ranks=a['ranks'];assert ranks.shape==(len(df),2) and np.isfinite(ranks).all() and (ranks>=1).all() and (ranks<=101).all()
                allrr[arm,seed]=1./ranks.astype(float)
            hashes[f'{arm}/{seed}']=h
    return np.stack([allrr[ARMS[0],s] for s in SEEDS]),np.stack([allrr[ARMS[1],s] for s in SEEDS]),hashes

def interval(values):return np.quantile(values,[.025,.975]).tolist()
def paired_stats(x,src,masks,B=5000,seed=20261206):
    """x: seed x query; masks: [(mask, coefficient)] with common source resamples."""
    _,code=np.unique(src,return_inverse=True);n=int(code.max()+1);rng=np.random.default_rng(seed);sb=np.empty(B);cb=np.empty(B);nans=0
    cnt=[];sums=[];seed_effect=np.zeros(3)
    for mask,w in masks:
        if not mask.any():return {'status':'EMPTY_GROUP'}
        c=np.bincount(code[mask],minlength=n);a=np.stack([np.bincount(code[mask],weights=x[i,mask],minlength=n) for i in range(3)])
        cnt.append(c);sums.append((a,w));seed_effect+=w*x[:,mask].mean(1)
    observed=float(seed_effect.mean())
    for b in range(B):
        p=rng.integers(n,size=n);j=rng.integers(3,size=3)
        if any(c[p].sum()==0 for c in cnt):sb[b]=cb[b]=np.nan;nans+=1;continue
        sb[b]=sum(w*a[:,p].sum(1).mean()/c[p].sum() for c,(a,w) in zip(cnt,sums))
        cb[b]=sum(w*a[j][:,p].sum(1).mean()/c[p].sum() for c,(a,w) in zip(cnt,sums))
    sb=sb[np.isfinite(sb)];cb=cb[np.isfinite(cb)];assert len(sb)>=B*.95,'Too few cluster observations'
    se=seed_effect.std(ddof=1)/np.sqrt(3);rad=t.ppf(.975,2)*se
    return dict(status='OK',effect=observed,source_ci=interval(sb),crossed_ci=interval(cb),seed_t_ci=[observed-rad,observed+rad],seed_effects=seed_effect.tolist(),positive_seeds=int((seed_effect>0).sum()),p_source=(1+int((np.abs(sb-observed)>=abs(observed)).sum()))/(len(sb)+1),bootstrap_valid=len(sb),bootstrap_requested=B)
def holm(rows):
    ordered=sorted([r for r in rows if r['status']=='OK'],key=lambda r:r['p_source']);last=0
    for i,r in enumerate(ordered):last=max(last,min(1,(len(ordered)-i)*r['p_source']));r['p_source_holm']=last

def run(runs,lock,groups,out,mode):
    df=pd.read_csv(groups);df=df[df.split=='test'].copy() if 'split' in df else df;assert df.event_index.is_unique and set(df.group)<=set(['low','mid','high'])
    s,d,hashes=load(runs,lock,df,mode);diff=d-s;src=df.src.to_numpy();g=df.group.to_numpy();sign=df.signed_trend.to_numpy();zero=df.day_count.to_numpy()==0
    rows=[]
    def add(label,x,masks,kind):
        row=paired_stats(x,src,masks);row.update(label=label,kind=kind,queries=[int(m.sum()) for m,_ in masks],source_counts=[len(np.unique(src[m])) for m,_ in masks]);rows.append(row)
    if mode=='wiki':
        # Report all 3 x 3 groups including empty/sparse; no inference if <100 queries or <50 sources.
        for j,cn in enumerate(['ordinary','difficult']):
            for grp in ['low','mid','high']:
                for sub,mask in [('no_recent',zero),('declining_nonzero',(sign<0)&~zero),('nondeclining_nonzero',(sign>=0)&~zero)]:
                    m=(g==grp)&mask;label=f'{cn}:{grp}:{sub}'
                    if m.sum()<100 or len(np.unique(src[m]))<50:
                        rows.append(dict(status='DESCRIPTIVE_ONLY_SPARSE',label=label,kind='exploratory_signed',queries=[int(m.sum())],source_counts=[len(np.unique(src[m]))],effect=float(diff[:,m,j].mean()) if m.any() else None,seed_effects=diff[:,m,j].mean(1).tolist() if m.any() else None));continue
                    add(label,diff[:,:,j],[(m,1)],'exploratory_signed')
        holm(rows)
    else:
        mid=g=='mid';low=g=='low';high=g=='high'
        add('difficult_mid_primary',diff[:,:,1],[(mid,1)],'primary')
        # All secondary contrasts reported regardless of primary result. Holm controls source-conditional family.
        for j,cn in enumerate(['ordinary','difficult']):
            for grp,m in [('low',low),('mid',mid),('high',high)]:
                if j==1 and grp=='mid':continue
                add(f'{cn}:{grp}',diff[:,:,j],[(m,1)],'secondary')
        for other,m in [('low',low),('high',high)]:add(f'difficult:mid-minus-{other}',diff[:,:,1],[(mid,1),(m,-1)],'secondary')
        add('ordinary_mid_margin_2pct',d[:,:,0]-.98*s[:,:,0],[(mid,1)],'secondary_noninferiority')
        holm([r for r in rows if r['kind'].startswith('secondary')])
    out.mkdir(exist_ok=True,parents=True);(out/'paired_rank_diagnostics.json').write_text(json.dumps(dict(mode=mode,status='EXPLORATORY_ONLY' if mode=='wiki' else 'EXTERNAL_RESULT_REQUIRES_REVIEW',rank_hashes=hashes,group_hash=sha(groups),lock_hash=sha(lock),note='3 seeds limit seed and crossed uncertainty; t interval conditional on fixed queries, source CI conditional on fitted seeds, crossed bootstrap sensitivity not calibrated proof',rows=rows),indent=2,allow_nan=False),encoding='utf-8');pd.DataFrame(rows).to_csv(out/'paired_rank_diagnostics.csv',index=False);print(pd.DataFrame(rows).to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--runs',type=Path,required=True);p.add_argument('--lock',type=Path,required=True);p.add_argument('--groups',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=['wiki','external'],required=True);a=p.parse_args();run(a.runs,a.lock,a.groups,a.out,a.mode)
