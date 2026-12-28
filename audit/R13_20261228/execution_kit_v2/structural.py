"""Existing structural baselines, replayed on the exact R10 query sets.
Finite-step Time-decay PPR is a reference reimplementation of published equations.
Base3 uses the pinned authors' source without changing its scoring functions.
"""
from collections import defaultdict
import importlib, math, sys, time
from pathlib import Path
import numpy as np
from r13_common import need,candidates,rr_rank,aggregate,val_mask,verify_repo

# Fixed BEFORE any new baseline scores: 12 PPR configurations; no expansion after seeing test.
PPR_GRID=[{'half_life_days':h,'aggregation':a,'steps':l,'restart':.15} for h in (7.,30.,None) for a in ('last','sum') for l in (2,3)]
BASE3_GRID=[{'K':k,'method':'multi_conf','decay':.95,'time_window':1000000,'co_weight':1.,'mem_span':.1} for k in (100,1000,10000)]

class DecayPPR:
    def __init__(self,config):
        self.h=config['half_life_days'];self.rate=0. if self.h is None else math.log(2)/(self.h*86400.)
        self.aggregation=config['aggregation'];self.steps=config['steps'];self.alpha=config['restart'];self.adj={};self.cache={}
        need(self.aggregation in ('last','sum') and self.steps in (2,3),'Unregistered PPR config')
    def update(self,u,v,t):
        u=int(u);v=int(v);need(u!=v,'Self-loop in R10 input');g=self.adj.setdefault(u,{});h=self.adj.setdefault(v,{})
        lw=self.rate*float(t)
        if self.aggregation=='sum' and v in g:lw=float(np.logaddexp(g[v],lw))
        g[v]=h[u]=lw;self.cache.pop(u,None);self.cache.pop(v,None)
    def row(self,u):
        u=int(u)
        if u not in self.cache:
            row=self.adj.get(u,{})
            if not row:self.cache[u]={}
            else:
                mx=max(row.values());w={v:math.exp(x-mx) for v,x in row.items()};den=math.fsum(w.values())
                self.cache[u]={v:x/den for v,x in w.items()}
        return self.cache[u]
    def score(self,u,targets):
        u=int(u);targets=np.asarray(targets,dtype=np.int64);unique=np.unique(targets)
        p1=self.row(u);p2=defaultdict(float)
        for z,p in p1.items():
            if p:
                for v,w in self.row(z).items():p2[v]+=p*w
        a=self.alpha;b=1-a
        if self.steps==2:
            vals={int(v):a*(v==u)+a*b*p1.get(int(v),0.)+b*b*p2.get(int(v),0.) for v in unique}
        else:
            # Graph is undirected before row normalization, so incoming neighbors are known
            # from v's adjacency. Compute final walk mass at candidates without pruning.
            vals={}
            for v in unique:
                v=int(v);p3=math.fsum(p2.get(z,0.)*self.row(z).get(v,0.) for z in self.adj.get(v,{}) if p2.get(z,0.)>0.)
                vals[v]=a*(v==u)+a*b*p1.get(v,0.)+a*b*b*p2.get(v,0.)+b**3*p3
        return np.asarray([vals[int(v)] for v in targets.ravel()],dtype=np.float64).reshape(targets.shape)

class NativeBase3:
    def __init__(self,config,x,repo):
        self.cfg=config;self.commit=verify_repo(repo,'base3');sys.path.insert(0,str(Path(repo).resolve()));self.api=importlib.import_module('Base3')
        need(Path(self.api.__file__).resolve()==Path(repo).resolve()/'Base3.py','Wrong Base3 source import')
        self.pop=self.api.PopTrack(num_nodes=x.nodes,decay=config['decay'])
        self.comem=self.api.tCoMem(time_window=config['time_window'],co_occurrence_weight=config['co_weight'])
        n=x.train_end
        # Authors' training-prefix initialization, not test-trained.
        self.memory=self.api.edge_bank_time_window_memory(x.src[:n],x.dst[:n],x.ts[:n],window_mode='fixed',memory_span=config['mem_span'])
        self.pop.update_batch(x.dst[:n])
        for u,v,t in zip(x.src[:n],x.dst[:n],x.ts[:n]):self.comem.update(int(u),int(v),float(t))
        self.top=None
    def update_group(self,s,d,t):
        for u,v,ti in zip(s,d,t):
            self.memory[(int(u),int(v))]=float(ti);self.comem.update(int(u),int(v),float(ti))
        # Explicit R10 adaptation: no updates within a timestamp group before scoring.
        self.pop.update_batch(d);self.top=None
    def score(self,u,t,targets):
        if self.top is None:self.top=set(map(int,self.pop.predict_batch(K=min(self.cfg['K'],len(self.pop.popularity)))))
        unique=np.unique(targets);vals={int(v):float(self.api.full_interpolated_score(int(u),int(v),float(t),self.memory,self.pop,self.top,self.comem,method=self.cfg['method'])) for v in unique}
        return np.asarray([vals[int(v)] for v in targets.ravel()],dtype=np.float64).reshape(targets.shape)

def replay(x,method,config,repo=None,stop_after_queries=None):
    """All real events update state; only frozen first-link queries are scored.
    For a dev-only pilot a prefix cap is allowed but must not enter selection.
    """
    beg=time.perf_counter();n=x.train_end
    if method=='ppr':
        model=DecayPPR(config)
        for u,v,t in zip(x.src[:n],x.dst[:n],x.ts[:n]):model.update(u,v,t)
    else:model=NativeBase3(config,x,repo)
    upto=len(x.q) if stop_after_queries is None else min(len(x.q),stop_after_queries)
    rank=np.empty((upto,2));auc=np.empty_like(rank);idx=0;i=n
    while i<len(x.ts) and idx<upto:
        t=x.ts[i];j=int(np.searchsorted(x.ts,t,side='right'))
        while idx<upto and x.q[idx]<j:
            q=int(x.q[idx]);need(q>=i,'Query order violated');ids=candidates(x,idx)
            z=model.score(x.src[q],ids) if method=='ppr' else model.score(x.src[q],t,ids)
            r,a,_=rr_rank(z[None,:,:]);rank[idx]=r[0];auc[idx]=a[0];idx+=1
        if idx==upto:break
        if method=='ppr':
            for u,v,tt in zip(x.src[i:j],x.dst[i:j],x.ts[i:j]):model.update(u,v,tt)
        else:model.update_group(x.src[i:j],x.dst[i:j],x.ts[i:j])
        i=j
    need(idx==upto,'Incomplete frozen query replay')
    return rank,auc,{'seconds':time.perf_counter()-beg,'queries':idx,'full_replay':stop_after_queries is None}

def fit_structure(x,method,repo,out):
    grid=PPR_GRID if method=='ppr' else BASE3_GRID;rows=[];best=None;best_index=None
    for i,cfg in enumerate(grid):
        r,a,cost=replay(x,method,cfg,repo)
        early=aggregate(r,a,mask=val_mask(x));full=aggregate(r,a);row={'index':i,'config':cfg,'selection':early,'full_validation':full,'cost':cost};rows.append(row)
        print(x.ds,method,row,flush=True)
        key=(early['mrr'][1],early['mrr'][0])
        if best is None or key>best:
            best=key;best_index=i
            np.savez_compressed(out/'validation_ranks.npz',event_index=x.q,ranks=r,auc=a)
    return {'grid':rows,'selected':grid[best_index],'selected_index':best_index,'checkpoint_files':[]}
