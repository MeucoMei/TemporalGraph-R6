"""P11 frozen inputs and strictly earlier risk-set audit. Run from a separate directory."""
import os,sys,hashlib,json,datetime,math,time,importlib.util,bisect
from pathlib import Path
from collections import defaultdict
import numpy as np
R=Path(__file__).resolve().parent
P=R.parent/'private'; P.mkdir(exist_ok=True)
assert __debug__
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def hashf(p):return sha(p.read_bytes())
def read(p):return json.loads(p.read_bytes())
def save(p,data):
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(data,f,allow_nan=False,indent=2);f.write('\n')
def hashes(files):return {k:hashf(R/k) for k in files}
assert hashf(R/'inputs.json')=='132ae82c9ef9983f04f4f0b4b636aef49e444e37cce911c7f7db01eddc5682fb'
assert hashf(R/'protocol.md')=='aee2b1a137aeb9d96da9108664e8c8e2ed4004b1c06c8b82407c04e1dccb5c60'
spec=read(R/'inputs.json');sites=list(spec)
assert sites==['facebook','greek','lkml','hn','w3c','enron']
day=86400;W=day*7
def load(site):
    m=spec[site];j=m['release']
    d=Path(os.environ['P11_ROOT'+str(j)]).resolve()
    f=d/'rel/history.py'
    assert hashf(f)==m['reader'] and hashf(d/'rel/sources'/('structure%d.json'%j))==m['structure']
    assert hashf(d/'rel/SHA256SUMS.txt')==m['manifest']
    mod=importlib.util.spec_from_file_location('prior',f);q=importlib.util.module_from_spec(mod);mod.loader.exec_module(q)
    a,h=q.ingest(site)
    assert h['sha']==m['sha256'] and h['member_sha']==m['inner'] and len(a)==m['n'] and a[-1,2]==m['last']
    assert not a[:,3].any() and (np.diff(a[:,2])>=0).all() and (a[:,0]!=a[:,1]).all() and a[:,:2].min()>=0
    return a,h
endnames='sent received targets sources degree age idle send_idle receive_idle sent7 received7 sentprev receivedprev sent1 received1'.split()
edges='m oo oi io ii jaccard ra sum_degree max_degree nearest_u nearest_v ar br ap bp expected_r expected_p decay_u decay_v joint_receipts'.split()
labels=['u_'+k for k in endnames]+['v_'+k for k in endnames]+edges
matched='received sent degree active7 idle_hours sources age_hours active_prev ar br ap bp m'.split()
extra='jr jp'.split()
fields=labels+extra
idx=fields.index
class Past:
    def __init__(self,n):
        self.out=defaultdict(set);self.ins=defaultdict(set)
        self.nbr=defaultdict(dict);self.sent=defaultdict(list);self.received=defaultdict(list)
        self.co=defaultdict(list)
        self.a=np.zeros((n,5),np.int64)
        self.clock=-1
    def update(self,t,batch):
        assert t>self.clock;self.clock=t
        multi=defaultdict(set);a=self.a
        for u,v,_,_ in batch:
            self.out[u].add(v);self.ins[v].add(u);self.sent[u].append(t);self.received[v].append(t)
            self.nbr[u][v]=self.nbr[v][u]=t
            if not a[u,0]:a[u,0]=t
            if not a[v,0]:a[v,0]=t
            a[u,1]=a[v,1]=t;a[u,2]+=1;a[v,3]+=1
            a[u,4]=len(self.nbr[u]);a[v,4]=len(self.nbr[v]);multi[u].add(v)
        for S in multi.values():
            if len(S)>1:
                for u in S:self.co[u].append(S)
    def endpoints(self,v,t):
        assert self.clock<t
        sent=self.sent[v];rec=self.received[v]
        def elapsed(x):return t-x[-1] if x else 0
        def counts(x):
            k=bisect.bisect_left(x,t-W)
            return len(x)-k,k-bisect.bisect_left(x,t-2*W,0,k),len(x)-bisect.bisect_left(x,t-day,k)
        a,b,c=counts(sent);d,e,f=counts(rec)
        return (len(sent),len(rec),len(self.out[v]),len(self.ins[v]),len(self.nbr[v]),t-int(self.a[v,0]),t-int(self.a[v,1]),elapsed(sent),elapsed(rec),a,d,b,e,c,f)
    def pair(self,u,v,t,eu,ev):
        nu,nv=self.nbr[u],self.nbr[v]
        common=nu.keys() & nv.keys();m=len(common)
        assert v not in nu and u!=v and self.clock<t
        x,y=(self.co[u],self.co[v]) if len(self.co[u])<len(self.co[v]) else (self.co[v],self.co[u])
        key=v if x is self.co[u] else u
        together=sum(key in s for s in x)
        if not m:return eu+ev+(0,)*19+(together,0,0)
        mx=ds=ar=br=ap=bp=jr=jp=0;ra=du=dv=0.;au=av=t
        for z in sorted(common):
            d=len(self.nbr[z]);mx=max(mx,d);ds+=d;ra+=1/d
            a,b=t-nu[z],t-nv[z];au=min(au,a);av=min(av,b)
            du+=math.exp(-a/day);dv+=math.exp(-b/day)
            r=a<=W;s=b<=W;i=W<a<=2*W;j=W<b<=2*W
            ar+=r;br+=s;ap+=i;bp+=j;jr+=r and s;jp+=i and j
        oo,oi,io,ii=(len(A&B) for A in [self.out[u],self.ins[u]] for B in [self.out[v],self.ins[v]])
        return eu+ev+(m,oo,oi,io,ii,m/(len(nu)+len(nv)-m),ra,ds,mx,au,av,ar,br,ap,bp,ar*br/m,ap*bp/m,du,dv,together,jr,jp)
    def match(self,u,t,pos,other,eu):
        m=pos[30]
        if m<2 or not len(other):return None
        ev=pos[15:30];a=self.a
        lo,hi=self.idle_bounds(ev[6]);q=other[(a[other,1]>=t-hi)&(a[other,1]<=t-lo)]
        for col,key in [(3,1),(2,0),(4,4)]:
            base=1<<((1+ev[key]).bit_length()-1)
            q=q[(a[q,col]>=base-1)&(a[q,col]<2*base-1)]
        target=profile(pos);best=math.inf;keep=None
        for v in q.tolist():
            if len(self.nbr[u].keys() & self.nbr[v].keys())!=m:continue
            e=self.endpoints(v,t)
            if (1+e[9]+e[10]).bit_length()!=(1+ev[9]+ev[10]).bit_length():continue
            row=self.pair(u,v,t,eu,e);r=profile(row)
            assert all(int(s)==int(h) for s,h in zip(target[:5],r[:5]))
            diff=sum((x-y)**2 for x,y in zip(target,r))
            if diff<best:best=diff;keep=(v,r,real(row))
        if keep is None:return None
        return (keep[0],target,keep[1],real(pos)-keep[2])
    def idle_bounds(self,t):
        b=1<<((3600+t).bit_length()-1)
        while b*3600>3600+t:b//=2
        return (b-1)*3600,(2*b-1)*3600-1
def profile(row):
    v=row[15:30]
    return tuple(math.log2(1+k) for k in (v[1],v[0],v[4],v[9]+v[10],v[6]/3600,v[3],v[5]/3600,v[11]+v[12],*row[41:45]))+(row[30],)
def real(row):return row[50]-row[45]-row[51]+row[46]
def extract(site,phase):
    start=time.perf_counter()
    a,h=load(site);n=len(a);si=sites.index(site)
    cut1,cut2=[int(a[n*i//100,2]) for i in (10,70)]
    assert cut2 in h['cut_seconds']
    expected=sum(h['no_reverse_queries'][h['cut_seconds'].index(cut2)+1:])
    limit=n if phase else np.searchsorted(a[:,2],cut2,side='right')
    u_limit=expected if phase else sum(h['no_reverse_queries'])-expected
    hist=Past(int(a[:,:2].max())+1)
    rng=np.random.Generator(np.random.PCG64(11101+si))
    hq=hashlib.sha256();raw=hashlib.sha256();fit=hashlib.sha256()
    X=np.empty((u_limit*20,52),np.float32);meta=[];matches=[]
    counts=[0,0,0];skips=[0,0];ms=0;last=0
    starts=np.r_[0,np.flatnonzero(np.diff(a[:limit,2]))+1,limit]
    for l,r in zip(starts[:-1],starts[1:]):
        batch=a[l:r].tolist();t=batch[0][2];part=int(t>cut1)+int(t>cut2)
        by=defaultdict(set)
        for u,v,_,_ in batch:
            if hist.a[u,2] and hist.a[v,3] and v not in hist.nbr[u]:by[u].add(v)
        for u in sorted(by):
            lab=by[u];counts[part]+=len(lab)
            if not part:continue
            ok=hist.a[:,3]>0;ok[u]=False
            if hist.nbr[u]:ok[list(hist.nbr[u])]=False
            assert ok[list(lab)].all()
            ok[list(lab)]=False
            q=np.flatnonzero(ok)
            if len(q)<19:skips[part-1]+=len(lab);continue
            if part-1==phase:eu=hist.endpoints(u,t)
            for v in sorted(lab):
                neg=rng.choice(q,19,replace=False)
                ix=np.r_[t,u,v,neg].astype('<i8').tobytes()
                if part==1:fit.update(ix)
                if part-1!=phase:continue
                assert not (set(neg)&lab) and len(set(neg))==19
                hq.update(ix)
                row=hist.pair(u,v,t,eu,hist.endpoints(v,t))
                j=len(meta)
                X[j*20]=row
                for kk,y in enumerate(neg.tolist(),1):
                    X[j*20+kk]=hist.pair(u,y,t,eu,hist.endpoints(y,t))
                if phase:
                    m=hist.match(u,t,row,q,eu)
                    if m:matches.append((j,*m))
                meta.append((u,v,t))
                if len(meta)%5000==0:print(site,phase,len(meta),round(time.perf_counter()-start,2),now(),flush=True)
        hist.update(t,batch)
    assert sum(counts[:2])==sum(h['no_reverse_queries'])-expected
    if phase:assert counts[2]==expected
    assert counts[phase+1]-skips[phase]==len(meta) and len(meta)
    X=X[:20*len(meta)];assert np.isfinite(X).all()
    for m in range(2):
        assert np.all(X[:,50+m]<=np.minimum(X[:,41+m*2],X[:,42+m*2]))
    r=dict(site=site,cuts=[cut1,cut2],sample_hash=hq.hexdigest(),fit_sample=fit.hexdigest(),columns=fields,
           covariate_hash=sha(memoryview(X)),counts=counts,skips=skips,retained=len(meta),matches=len(matches),seconds=time.perf_counter()-start)
    return X,np.asarray(meta),matches,r
def signals(X,si,phase):
    # Reconstruct from integer counts in double precision.
    m=X[:,30].astype('int64');draw=[];ex=[]
    for j in (0,1):
        a,b=X[:,41+2*j:43+2*j].astype('int64').T
        e=a*b/np.maximum(1,m)
        assert np.allclose(e,X[:,45+j],rtol=1e-6)
        rng=np.random.Generator(np.random.PCG64(11200+si*10+2*phase+j))
        d=rng.hypergeometric(a,m-a,b)
        draw.append(d-e);ex.append(X[:,50+j]-e)
    return np.asarray([ex[0]-ex[1],draw[0]-draw[1]],np.float32)
