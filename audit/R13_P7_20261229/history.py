"""P7. Public source hashes, strictly pre-second observations, outcome-free universe and features."""
from pathlib import Path
from collections import defaultdict
import hashlib, gzip, json, time, datetime
import numpy as np
root=Path(__file__).resolve().parent
priv=root.parent/'private'
src=root.parent/'sources'
sites=['mathoverflow','higgs_reply']
names=['in','unique_in','out','since_last','since_first','exp_1d','common_out','directed_two','reverse','reverse_count','reverse_delay','src_mutual','dst_mutual']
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
    assert site in sites
    p=root/'sources/multilayer.json'
    assert filehash(p)=='a262c3279c60c6f692bd865d79a1549a24a180d27678c9b20aedbee08cb0a04c'
    spec=read(p);metadata=spec[site];lst=[]
    def load(name):
        h=spec['files'][name];data=(src/name).read_bytes()
        assert sha(data)==h['sha']
        b=gzip.decompress(data);assert sha(b)==h['member_sha']
        return b
    if site=='mathoverflow':
        for i,k in enumerate(('a2q','c2q','c2a')):
            a=np.fromstring(load('sx-mathoverflow-'+k+'.txt.gz').decode('ascii'),dtype='i8',sep=' ').reshape(-1,3)
            assert len(a)==metadata['layers'][k]['rows']
            lst.append(np.c_[a,np.full(len(a),i)])
    else:
        data=load('higgs-activity_time.txt.gz')
        def parse(line):
            u,v,t,l=line.split()
            return int(u),int(v),int(t),{b'RE':0,b'MT':1,b'RT':2}[l]
        lst=[np.fromiter((parse(line) for line in data.splitlines()),dtype='(4,)i8')]
    a=np.concatenate(lst);del lst
    a=a[(a[:,0]!=a[:,1])&(a[:,2]>0)]
    a=a[np.argsort(a[:,2],kind='stable')]
    assert a[:,:2].min()>=0 and len(a)==sum(x['clean'] for x in metadata['layers'].values())
    times=a[a[:,3]==0,2]
    assert [int(times[len(times)*i//100]) for i in (70,85)]==metadata['cut_seconds']
    return a,metadata
class State:
    def __init__(self,a):
        n=int(a[:,:2].max())+1
        self.ins=np.zeros(n,dtype='int64');self.outs=self.ins.copy()
        self.ud=self.ins.copy();self.last=self.ins.copy();self.first=self.ins.copy()
        self.dec=np.zeros(n);self.ratio=self.dec.copy();self.mut=self.ins.copy()
        self.A=defaultdict(set);self.B=defaultdict(set)
        self.allout=defaultdict(set);self.allin=defaultdict(dict)
        receivers=np.unique(a[a[:,3]==0,1])
        self.key=np.asarray(sorted(map(int,receivers),key=lambda k:sha(('P7|'+str(k)).encode('ascii'))))
        self.ok=np.zeros(n,dtype=bool);self.clock=0
        self.rc=self.ins.copy();self.delay=self.ins.copy();self.co=self.ins.copy();self.path=self.ins.copy()
    def update(self,u,v,t,kind):
        self.allout[u].add(v)
        prev=self.allin[v].get(u)
        self.allin[v][u]=(prev[0]+1 if prev else 1,t)
        self.clock=t
        if kind:return
        if self.ins[v]==0:self.first[v]=t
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
        assert self.ins[ids].min()>0 and self.last[ids].max()<t and (ids!=u).all()
        assert len(ids)==int(self.ok.sum()-was.sum())
        return ids
    def features(self,ids,t,u):
        x=np.empty((len(ids),13),dtype='float64',order='F')
        x[:,0]=self.ins[ids];x[:,1]=self.ud[ids];x[:,2]=self.outs[ids]
        x[:,3]=t-self.last[ids];x[:,4]=t-self.first[ids]
        x[:,5]=self.dec[ids]*np.exp(-x[:,3]/86400.)
        x[:,6]=self.co[ids];x[:,7]=self.path[ids];x[:,8]=self.rc[ids]>0
        x[:,9]=self.rc[ids];x[:,10]=self.delay[ids];x[:,11]=self.ratio[u];x[:,12]=self.ratio[ids]
        np.log1p(x[:,:8],out=x[:,:8]);np.log1p(x[:,9:11],out=x[:,9:11])
        assert np.isfinite(x).all() and ((x[:,10]>0)==(x[:,8]>0)).all() and x[:,11:].max()<=1
        return x
def stream(site,phase,receipt):
    a,meta=ingest(site);S=State(a);k={'dev':1,'test':2}[phase]
    lo,hi=np.searchsorted(a[:,2],meta['cut_seconds'],side='right')
    lo,hi=(lo,hi) if k==1 else (hi,len(a))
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
        for u,v,_,layer in batch:S.update(u,v,t,layer)
    checks=dict(warm_first_role_unique=n,warm_senders=len(senders),lists=m,no_reverse_queries=novel,
                no_reverse_senders=len(fresh),candidate_min=min(sizes),candidate_max=max(sizes),slots=sum(sizes),list_slots=slots)
    for key,z in checks.items():assert z==meta[key][k],(key,z,meta[key][k])
    assert novel>=300 and len(fresh)>=100
    receipt.update(dict(site=site,phase=phase,events=meta['n_events'][k],queries=n,senders=len(senders),
                candidate_sizes=np.percentile(sizes,[0,25,50,75,100]).tolist(),query_sha256=qid.hexdigest(),
                list_sha256=cid.hexdigest(),previous_cut=meta['cut_seconds'][k-1],**checks))
