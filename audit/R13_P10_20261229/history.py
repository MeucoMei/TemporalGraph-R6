"""P10. Public source hashes, strictly pre-second observations, outcome-free universe and features."""
from pathlib import Path
from collections import defaultdict
import hashlib, gzip, json, time, datetime
import numpy as np
root=Path(__file__).resolve().parent
priv=root.parent/'private'
src=root.parent/'sources'
sites=['w3c','enron']
names=['in','unique_in','out','since_last','since_first','exp_1d','common_out','directed_two','reverse','reverse_count','reverse_delay','src_mutual','dst_mutual','common_in','reverse_two','since_send','exp_1h','sent_1d','path_time']
names+=['joint','last_joint','dec_joint','s_unique','s_total']
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(p):return sha(p.read_bytes())
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def write(p,data):
    with p.open('x',encoding='utf8',newline='\n') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False);f.write('\n')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def digest(h,arr):
    x=np.asarray(arr,dtype='<i8')
    h.update(np.array([x.size],dtype='<i8').tobytes());h.update(x.tobytes())
def ingest(site):
    assert site in sites and __debug__
    p=root/'sources/structure10.json'
    assert filehash(p)=='3f774a504bed115b2cec99d243ada56ed5f1548c7c9e17286a175b3b43f2a934'
    meta=read(p)[site]
    import runpy,os
    program=root/'sources/structure10.py'
    assert filehash(program)=='37a46d87f983a8b457f29d8db28361dedca5c7b376ee7f2703a017e9279be68e'
    old=os.getcwd()
    try:
        os.chdir(src)
        check,events=runpy.run_path(str(program))['data'](site)
    finally:os.chdir(old)
    assert all(meta[k]==val for k,val in check.items())
    a=np.zeros((len(events),4),dtype='int64');a[:,:3]=events
    assert list(a[[len(a)*i//100 for i in (10,35,55,70)],2])==meta['cut_seconds']
    return a,meta
class State:
    def __init__(self,a):
        n=int(a[:,:2].max())+1
        self.ins=np.zeros(n,dtype='int64');self.outs=self.ins.copy()
        self.ud=self.ins.copy();self.last=self.ins.copy();self.first=self.ins.copy()
        self.dec=np.zeros(n);self.ratio=self.dec.copy();self.mut=self.ins.copy()
        self.hour=self.dec.copy();self.sent=self.dec.copy();self.lastout=self.ins.copy()
        self.shared=self.ins.copy();self.reverse=self.ins.copy();self.past=self.dec.copy()
        self.A=defaultdict(set);self.B=defaultdict(set)
        self.allout=defaultdict(set);self.allin=defaultdict(dict)
        receivers=np.unique(a[a[:,3]==0,1])
        self.key=np.asarray(sorted(map(int,receivers),key=lambda k:sha(('P8|'+str(k)).encode('ascii'))))
        self.ok=np.zeros(n,dtype=bool);self.clock=0
        self.rc=self.ins.copy();self.delay=self.ins.copy();self.co=self.ins.copy();self.path=self.ins.copy()
        self.together=defaultdict(list)
        self.cc=self.ins.copy();self.cl=self.ins.copy();self.cd=self.dec.copy()
    def batch_update(self,batch):
        d=defaultdict(set)
        for u,v,t,layer in batch:
            self.update(u,v,t,layer)
            d[u].add(v)
        for values in d.values():
            if len(values)<2:continue
            seq=np.asarray(sorted(values))
            for v in seq:self.together[int(v)].append((t,seq))
    def update(self,u,v,t,kind):
        self.allout[u].add(v)
        prev=self.allin[v].get(u)
        self.allin[v][u]=(prev[0]+1 if prev else 1,t)
        self.clock=t
        if kind:return
        if self.ins[v]==0:self.first[v]=t
        self.hour[v]=self.hour[v]*np.exp((self.last[v]-t)/3600.)+1.
        self.sent[u]=self.sent[u]*np.exp((self.lastout[u]-t)/86400.)+1.
        self.lastout[u]=t
        self.dec[v]=self.dec[v]*np.exp((self.last[v]-t)/86400.)+1.
        self.last[v]=t;self.ins[v]+=1;self.outs[u]+=1
        if v not in self.A[u]:
            self.A[u].add(v);self.B[v].add(u);self.ud[v]=len(self.B[v])
            if u in self.A[v]:
                self.mut[u]+=1;self.mut[v]+=1
                self.ratio[u]=self.mut[u]/self.ud[u]
            self.ratio[v]=self.mut[v]/self.ud[v]
        self.ok[v]=True
    def universe(self,u,t):
        assert self.clock<t and self.outs[u]>0
        block=[u,*self.allout[u]];was=self.ok[block]
        self.ok[block]=False
        ids=self.key[self.ok[self.key]]
        self.ok[block]=was
        self.rc.fill(0);self.delay.fill(0)
        for v,(n,t0) in self.allin[u].items():
            self.rc[v]=n;self.delay[v]=t-t0
        self.co.fill(0);self.path.fill(0)
        for z in self.A[u]:
            if self.A[z]:self.path[list(self.A[z])]+=1
            self.co[list(self.B[z])]+=1
        self.shared.fill(0);self.reverse.fill(0);self.past.fill(0)
        for z in self.B[u]:
            self.shared[list(self.A[z])]+=1
            if self.B[z]:self.reverse[list(self.B[z])]+=1
        for z in self.A[u]:
            tz=self.allin[z][u][1]
            for v in self.A[z]:
                self.past[v]+=np.exp((tz+self.allin[v][z][1]-2*t)/86400.)
        assert self.ins[ids].min()>0 and self.last[ids].max()<t and (ids!=u).all()
        assert len(ids)==int(self.ok.sum()-was.sum())
        self.cc.fill(0);self.cl.fill(0);self.cd.fill(0)
        for prev,seq in self.together[u]:
            assert t>prev
            self.cc[seq]+=1;self.cl[seq]=prev;self.cd[seq]+=np.exp((prev-t)/86400.)
        return ids
    def features(self,ids,t,u):
        x=np.empty((len(ids),24),dtype='float64',order='F')
        x[:,0]=self.ins[ids];x[:,1]=self.ud[ids];x[:,2]=self.outs[ids]
        x[:,3]=t-self.last[ids];x[:,4]=t-self.first[ids]
        x[:,5]=self.dec[ids]*np.exp(-x[:,3]/86400.)
        x[:,6]=self.co[ids];x[:,7]=self.path[ids];x[:,8]=self.rc[ids]>0
        x[:,9]=self.rc[ids];x[:,10]=self.delay[ids];x[:,11]=self.ratio[u];x[:,12]=self.ratio[ids]
        x[:,13]=self.shared[ids];x[:,14]=self.reverse[ids]
        x[:,15]=np.where(self.lastout[ids]>0,t-self.lastout[ids],0)
        x[:,16]=self.hour[ids]*np.exp(-x[:,3]/3600.)
        x[:,17]=self.sent[ids]*np.exp(-x[:,15]/86400.);x[:,18]=self.past[ids]
        np.log1p(x[:,13:19],out=x[:,13:19])
        x[:,19]=np.log1p(self.cc[ids]);x[:,20]=np.log1p(np.where(self.cl[ids]>0,t-self.cl[ids],0))
        x[:,21]=self.cd[ids];x[:,22]=np.log1p(len(self.A[u]));x[:,23]=np.log1p(self.outs[u])
        np.log1p(x[:,:8],out=x[:,:8]);np.log1p(x[:,9:11],out=x[:,9:11])
        assert np.isfinite(x).all() and ((x[:,10]>0)==(x[:,8]>0)).all() and x[:,11:13].max()<=1
        return x
def stream(site,phase,receipt):
    a,meta=ingest(site);S=State(a);k={'dev':1,'learn':2,'cal':3,'test':4}[phase]
    cuts=np.searchsorted(a[:,2],meta['cut_seconds'],side='right')
    lo,hi=cuts[k-1],(cuts[k] if k<4 else len(a))
    n=m=novel=slots=0;sizes=[];senders=set();fresh=set();qid=hashlib.sha256();cid=hashlib.sha256()
    starts=np.r_[0,np.flatnonzero(np.diff(a[:hi,2]))+1,hi]
    for i,j in zip(starts[:-1],starts[1:]):
        batch=a[i:j].tolist();t=batch[0][2]
        if i>=lo:
            by=defaultdict(set)
            for u,v,_,layer in batch:
                if layer==0 and S.outs[u] and S.ins[v] and v not in S.allout[u]:by[u].add(v)
            for u in sorted(by):
                ids=S.universe(u,t)
                digest(cid,[t,u]);digest(cid,ids)
                labels=sorted(by[u]);slots+=len(ids)
                for v in labels:
                    b=int(v not in S.allin[u])
                    digest(qid,[t,u,v,b]);novel+=b
                    if b:fresh.add(u)
                sizes.extend([len(ids)]*len(labels));n+=len(labels);m+=1;senders.add(u)
                yield S,t,u,ids,labels
        S.batch_update(batch)
    checks=dict(warm_first_role_unique=n,warm_senders=len(senders),lists=m,no_reverse_queries=novel,
                no_reverse_senders=len(fresh),candidate_min=min(sizes),candidate_max=max(sizes),slots=sum(sizes),list_slots=slots)
    for key,z in checks.items():assert z==meta[key][k],(key,z,meta[key][k])
    if k==4:assert n-novel>=300 and meta["reverse_senders"][k]>=100
    assert novel>=300 and len(fresh)>=100
    receipt.update(dict(site=site,phase=phase,events=meta['n_events'][k],queries=n,senders=len(senders),
                candidate_sizes=np.percentile(sizes,[0,25,50,75,100]).tolist(),query_sha256=qid.hexdigest(),
                list_sha256=cid.hexdigest(),previous_cut=meta['cut_seconds'][k-1],**checks))
