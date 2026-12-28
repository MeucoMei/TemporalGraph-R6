#!/usr/bin/env python3
"""Local synthetic tests; these are not real-dataset performance experiments."""
import json, math, tempfile, subprocess, sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from r13_common import rr_rank,batches,save,need,check
from audit_old import audit
from structural import DecayPPR,PPR_GRID,replay
from dygformer import PastNeighbors,fixed_padding

def run():
    rng=np.random.default_rng(131226);cases=0;maxerr=0.;neigh=0;overlap_bad=0;safe=0
    for k in range(24):
        s=rng.integers(1,8,70,dtype=np.int64);d=rng.integers(1,12,70,dtype=np.int64);d=np.where(s==d,12,d);t=np.cumsum(rng.integers(0,8,70)).astype(float)*86400.
        z=audit(s,d,t,np.zeros(len(t),dtype=int));overlap_bad+=int(z['old_unsorted_nodes']>0)
        disjoint=audit(s,d+20,t,np.zeros(len(t),dtype=int));assert disjoint['status']=='NO_EFFECT_FOR_ALL_QUERIES';safe+=1
        x=SimpleNamespace(src=s,dst=d,ts=t,nodes=13);g=PastNeighbors(x,8)
        for u in range(1,13):
            for qt in (t[0],t[20],t[40],t[-1],t[-1]+1):
                n,e,tt=g.get_all_first_hop_neighbors(np.array([u]),np.array([qt]));rows=[(t[i],i+1,d[i]) for i in range(len(t)) if s[i]==u and t[i]<qt]+[(t[i],i+1,s[i]) for i in range(len(t)) if d[i]==u and t[i]<qt];rows=sorted(rows,key=lambda q:q[0])[-7:]
                assert list(zip(tt[0],e[0],n[0]))==rows;neigh+=1
        for cfg in PPR_GRID:
            m=DecayPPR(cfg);W=np.zeros((13,13));cut=35
            while cut<len(t) and t[cut]==t[cut-1]:cut+=1
            qt=t[cut];h=cfg['half_life_days'];lam=0. if h is None else math.log(2)/(h*86400.)
            for u,v,ti in zip(s[:cut],d[:cut],t[:cut]):
                m.update(u,v,ti);w=math.exp(-lam*(qt-ti));W[u,v]=W[v,u]=w if cfg['aggregation']=='last' else W[u,v]+w
            den=W.sum(1);P=np.divide(W,den[:,None],out=np.zeros_like(W),where=den[:,None]>0)
            for u in (1,3,6,9):
                e=np.eye(13)[u];p=e.copy();a=cfg['restart']
                for _ in range(cfg['steps']):p=a*e+(1-a)*p@P
                actual=m.score(u,np.arange(13));err=float(np.max(np.abs(actual-p)));maxerr=max(maxerr,err);assert err<1e-12;cases+=1
    # Fixed padding does not depend on other pairs in the batch; one-second
    # distinctions survive at a late R10-style absolute timestamp.
    qt=np.array([182000001.,182000001.]);ids=np.array([1,2]);a=[np.array([3]),np.array([4,5,6])];e=[np.array([1]),np.array([2,3,4])];tt=[np.array([182000000.]),np.array([181999997.,181999998.,182000000.])]
    pad=fixed_padding(None,ids,qt,a,e,tt,2,8);solo=fixed_padding(None,ids[:1],qt[:1],a[:1],e[:1],tt[:1],2,8);assert all(np.array_equal(p[:1],z) for p,z in zip(pad,solo));assert (qt[0]-pad[2][0,1])==1. and pad[2].dtype==np.float64
    from compare_locked import bootstrap,holm
    boot=bootstrap(np.full((3,12),.05),np.repeat(np.arange(4),3),draws=200);assert np.allclose(boot['source_ci'],[.05,.05]) and np.allclose(boot['cross_ci'],[.05,.05]);assert np.allclose(holm([.02,.01,.04]),[.04,.03,.04])
    # Same-time group must be invisible to its own queries, but a later real event may affect scores.
    x=SimpleNamespace(src=np.array([1,2,4,1,1,3,1,2]),dst=np.array([2,3,5,3,4,4,5,5]),ts=np.array([0,1,2,3,3,3,4,5],float),q=np.array([3,4,6]),cand=np.tile(np.array([[2,5],[5,2]]),(3,1,1)),train_end=3,nodes=6,ds='SYNTHETIC')
    # replay enforces real rank interface (100 negative slots). Test directly with full synthetic arrays.
    cfg=PPR_GRID[0];m=DecayPPR(cfg)
    for u,v,t in zip(x.src[:3],x.dst[:3],x.ts[:3]):m.update(u,v,t)
    before=m.score(1,np.arange(6));m2=DecayPPR(cfg)
    for u,v,t in zip(x.src[x.ts<3],x.dst[x.ts<3],x.ts[x.ts<3]):m2.update(u,v,t)
    assert np.array_equal(before,m2.score(1,np.arange(6)))
    x.nodes=106;x.cand=np.tile(np.stack([np.arange(6,106),np.arange(105,5,-1)]),(len(x.q),1,1))
    replay_r,replay_a,_=replay(x,'ppr',cfg)
    for i,qi in enumerate(x.q):
        z=DecayPPR(cfg);mask=x.ts<x.ts[qi]
        for u,v,t in zip(x.src[mask],x.dst[mask],x.ts[mask]):z.update(u,v,t)
        from r13_common import candidates
        r,a,_=rr_rank(z.score(x.src[qi],candidates(x,i))[None,:,:]);assert np.array_equal(replay_r[i],r[0]) and np.array_equal(replay_a[i],a[0])
    sc=np.zeros((2,2,101));sc[1,:,0]=1.;r,a,_=rr_rank(sc);assert np.array_equal(r,[[51,51],[1,1]]) and np.array_equal(a,[[.5,.5],[1,1]])
    assert [(q.start,q.stop) for q in batches(np.array([0,1,1,2,3,3,3,4]),0,8,2)]==[(0,3),(3,7),(7,8)]
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);f=tmp/'bytes';f.write_bytes(b'abc');check(f,'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
        try:check(f,'0'*64);raise AssertionError('hash mismatch accepted')
        except RuntimeError:pass
        try:check(tmp/'missing','0'*64);raise AssertionError('missing accepted')
        except RuntimeError:pass
        p=subprocess.run([sys.executable,'run_baselines.py','lock','--dev-root',str(tmp/'missing_dev'),'--test-root',str(tmp/'test'),'--out',str(tmp/'release.json')],capture_output=True,text=True);assert p.returncode!=0 and not (tmp/'release.json').exists()
    return {'status':'PASS_SYNTHETIC_ONLY','random_graphs':24,'role_disjoint_identical':safe,'mixed_role_graphs_with_unsorted_old_index':overlap_bad,'dygformer_history_queries_vs_direct_reference':neigh,'ppr_dense_reference_comparisons':cases,'max_abs_ppr_error':maxerr,'tie_rank_test':'PASS','timestamp_batch_test':'PASS','fixed_padding_and_float64_test':'PASS','paired_bootstrap_and_holm_smoke':'PASS','strict_timestamp_replay_test':'PASS','hash_and_missing_input_rejection':'PASS','incomplete_release_rejection':'PASS','actual_base3_import_or_fit':'NOT_RUN_NO_UPSTREAM_CHECKOUT','actual_dygformer_fit':'NOT_RUN_NO_UPSTREAM_CHECKOUT_OR_CUDA','actual_r10_input_replay':'NOT_RUN_NO_PRIVATE_INPUT'}
if __name__=='__main__':
    j=run();print(json.dumps(j,indent=2));Path('local_selftest.json').write_text(json.dumps(j,indent=2)+'\n')
