"""Post-gate read-only verification. Reconstruct risk sets and pairings, never run inference."""
from events import *
import csv
def profile2(age,sen,rcv,alts,nn,nbr,u,v,t):
    import math
    logs=lambda x:math.log2(1+x)
    alln=nbr[u].keys()&nbr[v].keys()
    def windows(vec):
        return [len(vec)-bisect.bisect_left(vec,t-W),bisect.bisect_left(vec,t-W)-bisect.bisect_left(vec,t-2*W)]
    p,q=windows(sen[v]);r,s=windows(rcv[v])
    z=[len(rcv[v]),len(sen[v]),len(nbr[v]),p+r,(t-max(nbr[v].values()))/3600,len(alts[v]),(t-age[v])/3600,q+s]
    x=term(nbr,u,v,t)
    return np.asarray([logs(h) for h in z+list(x[1:5])]+[x[0]])
def term(nbr,u,v,t):
    shared=nbr[u].keys()&nbr[v].keys()
    ar={k for k in shared if nbr[u][k]>=t-W};br={k for k in shared if nbr[v][k]>=t-W}
    ap={k for k in shared if t-2*W<=nbr[u][k]<t-W};bp={k for k in shared if t-2*W<=nbr[v][k]<t-W}
    return tuple(map(len,[shared,ar,br,ap,bp,ar&br,ap&bp]))
def review(s):
    start=time.perf_counter()
    a,h=load(s);i=sites.index(s)
    fit=read(R/(s+'_fit.json'));rec=read(R/(s+'_score.json'))
    assert hashf(P/(s+'.npz'))==rec['sha']
    with np.load(P/(s+'.npz'),allow_pickle=False) as x:
        meta=x['meta'];w=x['matched'];terms=x['terms'];z=x['scores'];sig=x['signal']
    m=terms[:,0];q=terms[:,1:].T.astype(float)
    assert np.allclose(q[4]-q[5]-(q[0]*q[1]-q[2]*q[3])/np.maximum(m,1),sig[0],atol=1e-6)
    match={int(r[0]):r for r in w}
    n=0;tie=0;paired=0;deltas=0
    nbr=defaultdict(dict);age={};sen=defaultdict(list);rcv=defaultdict(list);alts=defaultdict(set)
    active=set();rng=np.random.default_rng(11101+i);hh=[hashlib.sha256(),hashlib.sha256()]
    t1,t2=rec['stream']['cuts']
    buckets=defaultdict(set)
    def key(v):return tuple((k+1).bit_length() for k in [len(rcv[v]),len(sen[v]),len(nbr[v])])
    times=np.unique(a[:,2],return_index=True)[1]
    for lo,hi in zip(times,np.r_[times[1:],len(a)]):
        batch=a[lo:hi].tolist();t=batch[0][2]
        if t>t1:
            by=defaultdict(set)
            for u,v,_,_ in batch:
                if sen[u] and v in active and u not in nbr[v]:by[u].add(v)
            for u in sorted(by):
                invalid={u}|nbr[u].keys()|by[u]
                # ascending risk set via masked active destinations
                keep=np.array(sorted(active.difference(invalid)),dtype=np.int64)
                if len(keep)<19:continue
                for v in sorted(by[u]):
                    neg=rng.choice(keep,size=19,replace=False)
                    hh[int(t>t2)].update(np.array([t,u,v,*neg],dtype='<i8').tobytes())
                    if t<=t2:continue
                    assert (u,v,t)==tuple(meta[n])
                    td=np.array([term(nbr,u,p,t) for p in [v,*neg.tolist()]])
                    assert np.array_equal(td,terms[n*20:n*20+20])
                    if td[0,0]>=2:
                        get=lambda p:profile2(age,sen,rcv,alts,None,nbr,u,p,t)
                        case=get(v);pool=[]
                        for k in sorted(buckets[key(v)]-invalid):
                            if (int(math.log2(1+(t-max(nbr[k].values()))/3600))!=int(case[4]) or
                               len(nbr[k].keys() & nbr[u].keys())!=case[-1]):continue
                            cp=get(k)
                            if int(cp[3])!=int(case[3]):continue
                            pool.append((sum(d*d for d in (cp-case)),k,cp))
                        assert bool(pool)==(n in match)
                        if pool:
                            d,k,cp=min(pool)
                            tie+=sum(h[0]==d for h in pool)>1
                            vec=match[n]
                            assert vec[1]==k and np.allclose(vec[2:15],case) and np.allclose(vec[15:28],cp)
                            def delta(k):
                                g,a1,a2,b1,b2,c1,c2=term(nbr,u,k,t)
                                return c1-c2-(a1*a2-b1*b2)/g
                            assert abs(vec[28]-(delta(v)-delta(k)))<1e-11
                            paired+=1
                    n+=1
        for u,v,_,_ in batch:
            for p in [u,v]:
                if p in active:buckets[key(p)].discard(p)
            nbr[u][v]=t;nbr[v][u]=t;age.setdefault(u,t);age.setdefault(v,t)
            sen[u].append(t);rcv[v].append(t);alts[v].add(u);active.add(v)
            for p in [u,v]:
                if p in active:buckets[key(p)].add(p)
    assert hh[0].hexdigest()==fit['stream']['sample_hash'] and hh[1].hexdigest()==rec['stream']['sample_hash']
    assert n==len(meta) and paired==len(match)
    info={}
    for a,k in enumerate('TS'):
        path=P/(s+'_'+k+'.txt')
        assert hashf(path)==fit['models'][path.name]
        txt=path.read_text('utf8').splitlines()
        assert 'max_feature_idx=50' in txt and sum(l.startswith('Tree=') for l in txt)==50
        splits=sum(l.split('=')[1].split().count('50') for l in txt if l.startswith('split_feature='))
        info[k]=dict(last_column_splits=splits,differing_lists_vs_C=int(np.any(z[a+2]!=z[1],axis=1).sum()))
    return dict(site=s,case_sets=n,term_rows=n*20,matched=paired,equal_distance_ties=int(tie),fit_and_score_digests=True,**info,seconds=time.perf_counter()-start)
if __name__=='__main__':
    y={'start':now(),'script':hashf(R/'diagnose.py'),'locked':hashf(R/'lock.json'),'sites':{}}
    assert read(R/'recheck.json')['status']=='PASS'
    for s in sites:
        y['sites'][s]=review(s);print(y['sites'][s],flush=True)
    y.update(end=now(),status='PASS')
    save(R/'diagnostic.json',y)
