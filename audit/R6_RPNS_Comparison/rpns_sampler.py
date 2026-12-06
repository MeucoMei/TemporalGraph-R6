"""RP-NS controlled adapters, not native TGB reproduction.
Paper power=.75; upstream training uses P <- decay*P + count, reset each epoch.
"""
from collections import defaultdict
import numpy as np
ARMS=('rpns90_global','rpns50_pool')
K=8
GRID=(.38,.5,.8,.9,.94,.95,.96,.98,.99,.999)

def batches(ts,first,last,size=200):
    while first<last:
        stop=min(first+size,last)
        if stop<last: stop=int(np.searchsorted(ts,ts[stop-1],side='right'))
        yield slice(first,stop);first=stop

def weighted(rng,candidates,weights,count):
    active=np.flatnonzero(weights>0);n=min(count,len(active))
    if n:
        p=weights[active];take=rng.choice(active,n,replace=False,p=p/p.sum())
    else:take=np.empty(0,dtype=int)
    if n<count:
        rest=np.setdiff1d(np.arange(len(candidates)),take,assume_unique=True)
        take=np.r_[take,rng.choice(rest,count-n,replace=False)]
    return candidates[take],count-n

class RPNSSampler:
    def __init__(self,data,seed,epoch,method,max_epochs,decay):
        assert method in ARMS and 0<decay<1
        self.data=data;self.method=method;self.decay=float(decay)
        self.rng=np.random.default_rng(np.random.SeedSequence([seed,epoch,11]))
        self.aux=np.random.default_rng(np.random.SeedSequence([seed,epoch,29]))
        self.catalog=np.unique(data.dst[:data.train_end]);self.totals=np.zeros(len(data.node),np.int64)
        self.pop=np.full(len(data.node),1e-15);self.head=self.batch_end=0
        self.counters={k:0 for k in ('loss_negative_slots','zero_risk_positives','positions_repeated_in_small_pool','history_selected','same_timestamp_exclusions','history_fallback','destination_proposals','eligible_nodes_considered','weighted_slots','weighted_zero_mass_fallback','weighted_batches','batches')}
    def select(self,batch):
        d=self.data;assert batch.start==self.batch_end
        out_s=np.repeat(d.src[batch,None],K,axis=1);out_d=np.zeros_like(out_s)
        hot=self.method=='rpns90_global' and self.aux.random()<.9
        self.counters['batches']+=1;self.counters['weighted_batches']+=int(hot)
        weights=self.pop**.75;i=batch.start
        while i<batch.stop:
            now=d.ts[i];end=int(np.searchsorted(d.ts,now,side='right'));assert end<=batch.stop
            np.add.at(self.totals,d.dst[self.head:i],1);self.head=i
            current=defaultdict(set)
            for s,v in zip(d.src[i:end],d.dst[i:end]):current[int(s)].add(int(v))
            visible=self.catalog[self.totals[self.catalog]>0]
            for j in range(i,end):
                allowed=visible[~np.isin(visible,tuple(current[int(d.src[j])]))];L=len(allowed)
                self.counters['eligible_nodes_considered']+=L
                if not L:self.counters['zero_risk_positives']+=1;continue
                if self.method=='rpns50_pool':
                    pool=self.rng.choice(allowed,min(128,L),replace=False);self.counters['destination_proposals']+=len(pool)
                    if L<K:draw=np.r_[pool,self.rng.choice(pool,K-L,replace=True)]
                    else:
                        a,fall=weighted(self.aux,pool[4:],weights[pool[4:]],4);draw=np.r_[pool[:4],a]
                        self.counters['weighted_slots']+=4-fall;self.counters['weighted_zero_mass_fallback']+=fall
                else:
                    self.counters['destination_proposals']+=L
                    if L<K:
                        pool=self.rng.choice(allowed,L,replace=False);draw=np.r_[pool,self.rng.choice(pool,K-L,replace=True)]
                    elif hot:
                        draw,fall=weighted(self.aux,allowed,weights[allowed],K)
                        self.counters['weighted_slots']+=K-fall;self.counters['weighted_zero_mass_fallback']+=fall
                    else:draw=self.rng.choice(allowed,K,replace=False)
                if L<K:self.counters['positions_repeated_in_small_pool']+=K-L
                out_d[j-batch.start]=draw
            i=end
        self.pop*=self.decay;np.add.at(self.pop,d.dst[batch],1);self.batch_end=batch.stop
        self.counters['loss_negative_slots']+=int(np.count_nonzero(out_d))
        return out_s,out_d

def calibrate(data):
    """PopTrack-only selection on early validation; no TGN fits or test scores."""
    q,c=data.candidates_for('validation');qt=data.ts[q];mid=qt[len(q)//2];early=qt<mid
    assert early.any();q=q[early];c=c[early];qt=qt[early]
    P=np.full((len(GRID),len(data.node)),1e-15);sums=np.zeros((len(GRID),2));dec=np.asarray(GRID)[:,None]
    for lo,hi in ((0,data.train_end),(data.train_end,data.val_end)):
        for sl in batches(data.ts,lo,hi):
            a=np.searchsorted(qt,data.ts[sl.start],side='left');b=np.searchsorted(qt,data.ts[sl.stop-1],side='right')
            if a<b:
                pos=P[:,data.dst[q[a:b]]][:,:,None,None];neg=P[:,c[a:b]]
                ranks=1+(neg>pos).sum(axis=-1)+.5*(neg==pos).sum(axis=-1);sums+=(1/ranks).sum(axis=1)
            P*=dec
            for k in range(len(GRID)):np.add.at(P[k],data.dst[sl],1)
            if lo==data.train_end and data.ts[sl.stop-1]>=mid:break
    result=sums/len(q);idx=max(range(len(GRID)),key=lambda i:(result[i,1],result[i,0],-abs(GRID[i]-.95),-GRID[i]))
    return {'status':'VALIDATION_ONLY_POPTRACK_CALIBRATION','test_scores_read':False,'early_validation_queries':len(q),'grid':[{'decay':x,'ordinary_mrr':float(y[0]),'difficult_mrr':float(y[1])} for x,y in zip(GRID,result)],'selected_decay':GRID[idx],'power':.75}

