"""Causal event replay. No message-level output outside private storage."""
from archive import *
def unit(x):
 n=np.linalg.norm(x)
 return x/n if n>1e-12 else x*0
def history(meta,vec,quotes,stop_at):
 qmap=defaultdict(set)
 for i,k in quotes:qmap[i].add(k)
 sent=defaultdict(list);out=defaultdict(dict);inc=defaultdict(dict);both=defaultdict(dict)
 rec=defaultdict(list);steps=defaultdict(list);active={}
 def recent(x,t):
  if not x:return 0
  return t-x[-1]
 def profile(u,t):
  ids=[]
  for i in reversed(sent[u]):
   if t-meta[i,0]>30*day:break
   ids.append(i)
  assert ids and 0<t-meta[ids[0],0]<=30*day
  t0=meta[sent[u][0],0]
  seq=meta[ids];nm=seq[:,0]>=(t-7*day);emp=np.linalg.norm(vec[ids],axis=1)>0
  qu=seq[:,7]>0;an=(seq[:,2]>=0)&(seq[:,2]!=u)&~qu
  def count(a):return int(a.sum())
  def profile_vec(mask):return unit(vec[np.array(ids)[mask]].sum(0))
  def activity(x):return [len(x),recent(x,t)]+[len(x)-__import__('bisect').bisect_left(x,t-z*day) for z in (7,30)]
  g=[len(sent[u]),len(ids),count(nm),t-t0,t-seq[0,0],len(out[u]),len(inc[u]),len(both[u])]+activity(steps[u])+activity(rec[u])
  roots=set(seq[:,4]);p={};frag=defaultdict(set);authors=set()
  for i,row in zip(ids,seq):
   if row[3]<0 or row[2]==u:continue
   p.setdefault(row[3],row[0]);authors.add(row[2])
   if i in qmap:frag[row[3]].update(qmap[i])
  c=[int(seq[:,6].sum()),count(qu),count(an),count(emp),count(emp&nm),count(emp&~nm),len(roots),len(p),len(frag),count(qu&nm),count(an&nm),len(authors)]
  return g,c,roots,p,frag,authors,unit(vec[ids].sum(0)),profile_vec(nm),profile_vec(~nm),profile_vec(qu),profile_vec(an),profile_vec(nm&qu)
 def pair(u,v,t,aa,bb):
  g,c,r,p,f,au,w,h,l,q,a,b=aa
  gg,cc,rr,pp,ff,av,ww,hh,ll,qq,aaa,bbq=bb
  z=both[u].keys()&both[v].keys()
  G=g+gg+[len(z),len(out[u].keys()&out[v].keys()),len(inc[u].keys()&inc[v].keys()),len(out[u].keys()&inc[v].keys()),len(inc[u].keys()&out[v].keys()),len(z)/max(1,len(both[u])+len(both[v])-len(z)),sum(1/len(both[i]) for i in sorted(z)),min((t-min(both[u][i],both[v][i]) for i in z),default=0)]
  C=c+cc+[w@ww,len(r&rr),len(au&av)]
  N=[b@aaa,bbq@a,q@aaa,qq@a]
  D=[h@hh,l@ll,h@hh-l@ll if all(np.any(k) for k in (h,hh,l,ll)) else 0,h@l,hh@ll,h@ll,l@hh]
  x=p.keys()&pp.keys()
  ages=[t-min(p[j],pp[j]) for j in x]
  X=[len(x),len(x)/max(1,len(p)+len(pp)-len(x)),min(ages,default=0),sum(ag<=day*7 for ag in ages),sum(bool(f[j]&ff[j]) for j in x if j in f and j in ff)]
  assert len(G)==40 and len(C)==27
  return G+C+N+D+X
 a=0
 while a<len(meta):
  t=meta[a,0]
  if t>=stop_at:break
  b=a+1
  while b<len(meta) and meta[b,0]==t:b+=1
  hits=defaultdict(set);queries=set()
  for i in range(a,b):
   _,u,v,j,root,late,n,q=meta[i]
   if v>=0 and v!=u:
    assert j>=0 and meta[j,0]<t and meta[j,1]==v
    hits[u].add(v)
    if not late:queries.add((u,v))
  if dt(3)<=t and queries:
   active={u:last for u,last in active.items() if t-last<=30*day}
   cache={}
   def row(u):
    if u not in cache:cache[u]=profile(u,t)
    return cache[u]
   for u,v in sorted(queries):
    if u not in active or v not in active or v in both[u]:continue
    choices=sorted(active.keys()-both[u].keys()-hits[u]-{u})
    def make(ids):
     assert len(set(ids))==20 and ids[0]==v and not (set(ids[1:])&hits[u])
     assert all(k!=u and k not in both[u] and k in active and active[k]<t for k in ids)
     return [pair(u,k,t,row(u),row(k)) for k in ids]
    yield (u,v,t),choices,make
  for i in range(a,b):
   _,u,v=meta[i,:3]
   sent[u].append(i);active[u]=t
   if v<0 or v==u:continue
   out[u][v]=inc[v][u]=both[u][v]=both[v][u]=t
   steps[u].append(t);rec[v].append(t)
  a=b
def stream(site,stop_at=dt(13),truncate=False):
 inp=P/(site+'_input.npz');r=read(R/(site+'_archive.json'))
 assert r['data']==hashf(inp) and r['code']==hashes(r['code'])
 with np.load(inp) as f:meta,vec,quotes=[f[k] for k in ('meta','vec','quotes')]
 if truncate:
  n=np.searchsorted(meta[:,0],stop_at);meta=meta[:n];vec=vec[:n];quotes=quotes[quotes[:,0]<n]
 gen=np.random.default_rng(12101+sites.index(site));rng=np.random.default_rng(12301+sites.index(site))
 for key,choices,make in history(meta,vec,quotes,stop_at):
  if len(choices)<19:yield key,None,None,None;continue
  ids=np.r_[key[1],gen.choice(choices,19,replace=False)]
  vals=np.asarray(make(ids),dtype=np.float64)
  assert vals.shape==(20,83) and np.isfinite(vals).all()
  yield key,ids,vals,rng.permutation(20)
def sample(site,phase):
 prefix=hashlib.sha256();data=[];meta=[];placebo=[];cand=[];n=0
 for key,ids,vals,order in stream(site,dt(9) if phase=='fit' else dt(13)):
  if key[2]<dt(9):
   prefix.update(np.array(key,dtype='i8').tobytes())
   if ids is not None:
    for x in [ids,vals,order]:prefix.update(x.tobytes())
   if phase!='fit':continue
  n+=1
  if ids is None:continue
  data.append(vals);meta.append(key);placebo.append(vals[order,67:]);cand.append(ids)
 arrays=[np.stack(a) for a in [meta,cand,data,placebo]]
 return arrays,dict(n_eligible=n,n=len(data),coverage=len(data)/n,fit_prefix=prefix.hexdigest(),sample=hashlib.sha256(b''.join(a.tobytes() for a in arrays)).hexdigest())
