"""Post hoc structural ceiling audit. Replay only scores and eligibility from sealed inputs.
No optimizing, refitting, threshold changes, new endpoints or sample selection.
"""
from history import *
import lock7,lightgbm as lgb
def run(site):
    r=read(root/(site+'_test.json'))
    p=priv/(site+'.npz')
    assert r['rows_sha256']==filehash(p) and r['lock']==lock7.check()
    with np.load(p,allow_pickle=False) as f:z={k:f[k] for k in ('t','u','v','U','base','tree','total','bprr')}
    b=np.load(priv/(site+'.npy'),allow_pickle=False)
    tree=lgb.Booster(model_file=str(priv/(site+'_tree.txt')))
    n=0;records=[];aux={};t0=time.perf_counter()
    for S,t,u,ids,labels in stream(site,'test',aux):
        X=S.features(ids,t,u)
        ref=np.argsort(-(X[:,:8]@b[:8]),kind='stable')
        scores=tree.predict(X,num_threads=2)
        alt=np.argsort(-scores,kind='stable')
        act=np.zeros(len(ids),bool);act[ref[:10]]=True;act[alt[:10]]=True
        pos=np.flatnonzero(act[ref])
        rev=X[ref[pos],8]==1
        # For each active V, the best possible probability of reaching rank
        # ten in the prefix-only relaxation is cap. With a positive individual
        # loss allowance the zero set is unchanged (mix with identity).
        d=1./(pos+1)
        active_ids=ref[pos]
        order=np.flatnonzero(~rev)
        order=order[np.lexsort((active_ids[order],-scores[active_ids[order]]))]
        a=len(order);m=len(rev)-a
        empty=not np.any(rev[:10]);mixed=m>0 and a>0
        cap=1. if m else 0.
        total=cap
        barrier=False
        for j in range(10,a+1) if m else ():
            slots=np.sort(order[:j])
            gap=float((d[:j]-d[slots]).sum())
            assert gap>=0
            full=slots[-1]<j
            assert full==(gap==0.)
            barrier=barrier or full
            bound=gap/(d[9]-d[j])
            cap=min(cap,bound)
            if j==a:total=min(total,bound)
        assert (not m or (cap==0.)==barrier) and cap<=total
        if barrier:assert empty
        for v in labels:
            y,=np.flatnonzero(ids==v)
            U=X[y,8]==0
            assert (t,u,v,U)==(z['t'][n],z['u'][n],z['v'][n],z['U'][n])
            ri,=np.flatnonzero(ref==y);ai,=np.flatnonzero(alt==y)
            assert z['base'][n,0]==1./(ri+1) and z['tree'][n,0]==1./(ai+1)
            if not U:
                for k in ('bprr','total'):
                    assert z[k][n,3]<=(cap if k=='bprr' else total)+1e-7
                    if not act[y] and ri>=10:assert z[k][n,3]<=1e-7
            records.append((U,ri<10,ai<10,barrier,mixed,empty,cap,act[y],z['bprr'][n,3],total))
            n+=1
    assert n==len(z['u']) and all(aux[k]==r[k] for k in ('list_sha256','query_sha256','queries','lists','slots'))
    U,ref,alt,wall,mixed,empty,cap,active,hits,total=map(np.asarray,zip(*records))
    sel=(~U)&(~ref)&alt
    return dict(n=n,identity=True,list_sha256=aux['list_sha256'],sealed_metrics=r['rows_sha256'],
                mixed_active_queries=int(sum(mixed)),saturated_prefix=int(sum(wall)),only_prefix=int(sum(wall&(total>0))),V_tree_only_top10=int(sum(sel)),
                V_tree_only_forced_zero=int(sum(wall&sel)),V_tree_only_reachable=int(sum(~wall&sel)),
                V_tree_only_group_only_forced_zero=int(sum(sel&(total==0))),V_tree_only_expectation=float(hits[sel].sum()),V_tree_only_sum_ceiling=float(cap[sel].sum()),
                V_target_inactive=int(sum(~active&~U)),U_target_inactive=int(sum(~active&U)),
                V_queries=int(sum(~U)),U_queries=int(sum(U)),seconds=time.perf_counter()-t0)
if __name__=='__main__':
    assert not __import__('sys').flags.optimize
    x=dict(start=stamp(),scope='post hoc exact reachability, conditional on fixed scores and active slots',script=filehash(Path(__file__)),lock=lock7.check(),sites={})
    for s in ('higgs_reply','mathoverflow'):
        x['sites'][s]=run(s);print(s,x['sites'][s],flush=True)
    x.update(end=stamp(),status='PASS')
    write(root/'reach.json',x)
