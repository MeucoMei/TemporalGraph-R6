"""Event stream and features. No candidate list ever depends on a query answer."""
from pathlib import Path
import numpy as np,hashlib,io,zipfile,datetime,json,time
root=Path(__file__).resolve().parent
priv=root.parent/'private'
src=root.parent/'sources'
keys={'digg':'ia-digg-reply','slashdot':'ia-slashdot-reply-dir'}
names=['in','unique_in','out','since_last','since_first','exp_1d','common_out','directed_two','reverse']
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
    key=keys[site];meta=read(root/'sources'/'positive_time.json')[key]
    p=src/(key+'.zip')
    assert filehash(p)==meta['sha']
    with zipfile.ZipFile(p) as z:b=z.read(meta['member'])
    assert sha(b)==meta['member_sha']
    a=np.loadtxt(io.BytesIO(b),comments='%',dtype='i8')
    assert a.shape==(meta['rows'],4) and (a[:,2]==1).all() and a[:,:2].min()>=0
    a=a[(a[:,3]>0)&(a[:,0]!=a[:,1])]
    a=a[np.argsort(a[:,3],kind='stable')][:,[0,1,3]]
    cuts=np.cumsum(meta['n_events'])
    assert cuts[-1]==len(a)
    for end,pct in zip(cuts,[.70,.85]):
        assert end==np.searchsorted(a[:,2],a[int(pct*len(a)),2],side='right')
    return a,meta,cuts
class State:
    def __init__(self,a):
        n=int(a[:,:2].max())+1
        self.ins=np.zeros(n,dtype='int64');self.outs=self.ins.copy()
        self.ud=self.ins.copy();self.last=self.ins.copy();self.first=self.ins.copy()
        self.dec=np.zeros(n)
        self.A=[set() for _ in range(n)];self.B=[set() for _ in range(n)]
        self.key=np.asarray(sorted(map(int,np.unique(a[:,:2])),key=lambda k:sha(('P6|'+str(k)).encode('ascii'))))
        # Unobserved slots do not enter any mask or feature.
        self.ok=np.zeros(n,dtype=bool);self.rev=self.ok.copy()
        self.co=self.ins.copy();self.path=self.ins.copy()
        self.clock=0
    def update(self,u,v,t):
        if self.ins[v]==0:self.first[v]=t
        self.dec[v]=self.dec[v]*np.exp((self.last[v]-t)/86400.)+1.
        self.last[v]=t;self.ins[v]+=1;self.outs[u]+=1
        self.A[u].add(v);self.B[v].add(u);self.ud[v]=len(self.B[v]);self.ok[v]=True
        self.clock=t
    def universe(self,u,t):
        assert self.clock<t and self.outs[u]>0
        block=[u,*self.A[u]]
        was=self.ok[block]
        self.ok[block]=False
        ids=self.key[self.ok[self.key]]
        self.ok[block]=was
        self.rev.fill(False);self.rev[list(self.B[u])]=True
        self.co.fill(0);self.path.fill(0)
        for z in self.A[u]:
            if self.A[z]:self.path[list(self.A[z])]+=1
            self.co[list(self.B[z])]+=1
        assert self.ins[ids].min()>0 and self.last[ids].max()<t
        return ids
    def features(self,ids,t):
        x=np.empty((len(ids),9),dtype='float64',order='F')
        x[:,0]=self.ins[ids];x[:,1]=self.ud[ids];x[:,2]=self.outs[ids]
        x[:,3]=t-self.last[ids];x[:,4]=t-self.first[ids]
        x[:,5]=self.dec[ids]*np.exp(-x[:,3]/86400.)
        x[:,6]=self.co[ids];x[:,7]=self.path[ids];x[:,8]=self.rev[ids]
        np.log1p(x[:,:8],out=x[:,:8])
        return x
def stream(site,phase,receipt):
    a,meta,cuts=ingest(site);S=State(a)
    k={'dev':1,'test':2}[phase];lo,hi=cuts[k-1:k+1];n=0;m=0
    sizes=[];senders=set();qid=hashlib.sha256();cid=hashlib.sha256()
    starts=np.r_[0,np.flatnonzero(np.diff(a[:hi,2]))+1,hi]
    for i,j in zip(starts[:-1],starts[1:]):
        batch=a[i:j].tolist();t=batch[0][2]
        if i>=lo:
            by={}
            for u,v,_ in batch:
                if S.outs[u] and S.ins[v] and v not in S.A[u]:
                    by.setdefault(u,set()).add(v)
            for u in sorted(by):
                ids=S.universe(u,t)
                assert len(ids)==np.count_nonzero(S.ins)-len(S.A[u])-int(S.ins[u]>0)
                assert (ids!=u).all()
                digest(cid,[t,u]);digest(cid,ids)
                labels=sorted(by[u])
                for v in labels:digest(qid,[t,u,v])
                sizes.extend([len(ids)]*len(labels));n+=len(labels);m+=1;senders.add(u)
                yield S,t,u,ids,labels
        for u,v,_ in batch:S.update(u,v,t)
    assert n==meta['warm_first_role_unique'][k] and len(senders)==meta['warm_senders'][k]
    assert n>=300 and len(senders)>=100
    receipt.update(dict(site=site,phase=phase,events=int(hi-lo),queries=n,senders=len(senders),lists=m,
        candidate_slots_query_weighted=sum(sizes),candidate_sizes=np.percentile(sizes,[0,25,50,75,100]).tolist(),
        query_sha256=qid.hexdigest(),list_sha256=cid.hexdigest(),previous_cut=int(a[lo-1,2]),
        first_time=int(a[lo,2]),last_time=int(a[hi-1,2])))
