"""R6 fixed-Wikipedia-threshold transfer check, no score access.
Run preflight on frozen validation candidates BEFORE training; test groups only after validation lock.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
CUTS=[0.6132838414745158,1.601321772257461]
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def activity_features(src,dst,t,q):
    # For each destination use sorted event timestamps; left search excludes all simultaneous events.
    assert np.all(t[1:]>=t[:-1]) and t[0]==0, 'Use the same relative-seconds clock as R6 Wikipedia (audit any conversion first)'
    result=np.empty((len(q),4),float)
    order=np.argsort(dst,kind='stable');cat,starts=np.unique(dst[order],return_index=True);ends=np.r_[starts[1:],len(order)]
    for node,lo,hi in zip(cat,starts,ends):
        rows=np.flatnonzero(dst[q]==node)
        if not len(rows):continue
        hist=t[order[lo:hi]];now=t[q[rows]];past=np.searchsorted(hist,now,'left');assert (past>0).all()
        day=past-np.searchsorted(hist,now-86400.,'left');month=past-np.searchsorted(hist,now-2592000.,'left')
        a=day/np.minimum(np.maximum(now,1.),86400.)*86400.;b=month/np.minimum(np.maximum(now,1.),2592000.)*86400.
        result[rows]=np.column_stack((day,month,past,np.log((a+.05)/(b+.05))))
    return result

def run(candidates,out,stage,lock=None):
    if stage=='test':
        assert lock and lock.is_file(),'Test grouping requires the frozen validation selection lock'
        val_lock=json.loads(lock.read_text(encoding='utf-8'))
        assert val_lock.get('status')=='REVIEWED_VALIDATION_LOCK','Invalid validation lock'
    meta=json.loads((candidates/'metadata.json').read_text(encoding='utf-8'));e=candidates/'all_positive_events.npz'
    with np.load(e,allow_pickle=False) as f:src,dst,t,split=[f[k] for k in ('src','dst','timestamp','split')]
    assert np.bincount(split).tolist()==meta['split_counts']
    label='validation' if stage=='preflight' else 'test';path=candidates/f'{label}_candidates.npz';exp=meta['candidate_summary'][label]
    assert sha(path)==exp['sha256'];code=1 if stage=='preflight' else 2
    with np.load(path,allow_pickle=False) as f:
        q=f['event_index'];assert len(q)==len(np.unique(q))==exp['eligible_queries'];assert np.all(split[q]==code)
        for k,a in [('src',src),('dst',dst),('timestamp',t)]:assert np.array_equal(a[q],f[k])
    feats=activity_features(src,dst,t,q);z=feats[:,3];groups=np.array(['low','mid','high'])[np.searchsorted(CUTS,np.abs(z),side='left')]
    frame=pd.DataFrame(dict(event_index=q,src=src[q],dst=dst[q],timestamp=t[q],day_count=feats[:,0].astype(int),month_count=feats[:,1].astype(int),cumulative_count=feats[:,2].astype(int),signed_trend=z,group=groups));out.mkdir(exist_ok=True,parents=True)
    groupfile=out/f'{label}_activity_groups.csv';frame.to_csv(groupfile,index=False)
    summary=frame.groupby('group').agg(queries=('event_index','size'),sources=('src','nunique')).reindex(['low','mid','high'],fill_value=0)
    status='ADEQUACY_SCREEN_PASS' if summary.loc['mid','queries']>=300 and summary.loc['mid','sources']>=200 else 'INSUFFICIENT_MID_COVERAGE'
    rec=dict(status=status if stage=='preflight' else 'TEST_GROUPS_GENERATED',stage=stage,dataset=candidates.name,cutoffs=CUTS,events_sha256=sha(e),metadata_sha256=sha(candidates/'metadata.json'),candidate_sha256=sha(path),group_sha256=sha(groupfile),validation_lock_sha256=sha(lock) if stage=='test' else None,counts=summary.to_dict(orient='index'),outcome_scores_read=False,coverage_screen={'min_mid_queries':300,'min_mid_sources':200,'note':'Adequacy screen, not statistical power guarantee; do not revise thresholds on failure'})
    (out/f'{label}_activity_group_receipt.json').write_text(json.dumps(rec,indent=2),encoding='utf-8');print(json.dumps(rec,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--candidates',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--stage',choices=['preflight','test'],required=True);p.add_argument('--lock',type=Path);a=p.parse_args();run(a.candidates,a.out,a.stage,a.lock)
