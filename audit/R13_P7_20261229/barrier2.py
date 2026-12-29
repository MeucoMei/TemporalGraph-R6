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
        alt=np.argsort(-tree.predict(X,num_threads=2),kind='stable')
        act=np.zeros(len(ids),bool);act[ref[:10]]=True;act[alt[:10]]=True
        pos=np.flatnonzero(act[ref])
        rev=X[ref[pos],8]==1
        # If no member of V is in the original top ten, any new top-ten V
        # consumes at least d_10-d_11 additional mass over the minimum for V.
        m=int(rev.sum());d=1./(pos+1)
        excess=float(d[rev].sum()-d[len(d)-m:].sum())
        assert excess>=-1e-10
        empty=not np.any(rev[:10]);mixed=m>0 and m<len(d)
        barrier=bool(mixed and empty and np.all(np.diff(rev.astype(int))>=0))
        if barrier:assert abs(excess)<1e-10
        cap=min(1.,max(0.,excess/(d[9]-d[10]))) if m and empty else float(bool(m))
        for v in labels:
            y,=np.flatnonzero(ids==v)
            U=X[y,8]==0
            assert (t,u,v,U)==(z['t'][n],z['u'][n],z['v'][n],z['U'][n])
            ri,=np.flatnonzero(ref==y);ai,=np.flatnonzero(alt==y)
            assert z['base'][n,0]==1./(ri+1) and z['tree'][n,0]==1./(ai+1)
            if not U:
                for k in ('bprr','total'):
                    assert z[k][n,3]<=cap+1e-7
                    if barrier:assert z[k][n,3]<=1e-7
            records.append((U,ri<10,ai<10,barrier,mixed,empty,cap,act[y],z['bprr'][n,3]))
            n+=1
    assert n==len(z['u']) and all(aux[k]==r[k] for k in ('list_sha256','query_sha256','queries','lists','slots'))
    U,ref,alt,wall,mixed,empty,cap,active,hits=map(np.asarray,zip(*records))
    sel=(~U)&(~ref)&alt
    return dict(n=n,identity=True,list_sha256=aux['list_sha256'],sealed_metrics=r['rows_sha256'],
                mixed_active_queries=int(sum(mixed)),ordered_separation=int(sum(wall)),V_tree_only_top10=int(sum(sel)),
                V_tree_only_forced_zero=int(sum(wall&sel)),V_tree_only_not_forced_by_this_test=int(sum(~wall&sel)),
                V_tree_only_expectation=float(hits[sel].sum()),V_tree_only_sum_ceiling=float(cap[sel].sum()),
                V_target_inactive=int(sum(~active&~U)),U_target_inactive=int(sum(~active&U)),
                V_queries=int(sum(~U)),U_queries=int(sum(U)),seconds=time.perf_counter()-t0)
if __name__=='__main__':
    assert not __import__('sys').flags.optimize
    x=dict(start=stamp(),scope='post hoc structural verification only',script=filehash(Path(__file__)),lock=lock7.check(),sites={})
    for s in ('higgs_reply','mathoverflow'):
        x['sites'][s]=run(s);print(s,x['sites'][s],flush=True)
    x.update(end=stamp(),status='PASS')
    write(root/'barrier2.json',x)
