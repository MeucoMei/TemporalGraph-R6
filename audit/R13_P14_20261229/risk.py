from state import *
pools=['uniform','recent']
methods=['G','B','R','T','S','W']
active_sites=['rh','ce']
def read_input(s):
 r=read(R/(s+'_archive.json'));f=P/(s+'_input.npz')
 assert r['code']==hashes(r['code']) and hashf(f)==r['data']
 with np.load(f) as v:z,x,q=[v[k] for k in ('meta','vec','quotes')]
 assert z.shape[1]==9 and not (np.diff(z[:,0])<0).any()
 return z,x,q
def stream(s,fit):
 z,x,q=read_input(s);stop=dt(9) if fit else dt(13)
 if fit:
  k=int(np.searchsorted(z[:,0],stop));z=z[:k];x=x[:k];q=q[q[:,0]<k]
 si=active_sites.index(s)
 take=[np.random.default_rng(k+si) for k in (14101,14201)]
 shuf=[np.random.default_rng(14301+si*2+j) for j in range(2)]
 c=Clock(z,x)
 for key,choices,make,active,neighbors,truth in history(z,x,q,stop):
  u,v,t=key
  c.advance(t)
  a=sorted(active.keys()-neighbors.keys()-{u},key=lambda y:(-active[y],y))[:50]
  assert v in truth and v not in neighbors
  if v in a:b=[y for y in a if y not in truth]
  else:b=None
  for j,l in enumerate((choices,b)):
   if l is None or len(l)<19:
    yield key,j,l is not None,None;continue
   ids=np.r_[v,take[j].choice(l,19,replace=False)]
   assert ids.dtype==np.int64 and len(set(ids))==20 and ids[0]==v and not set(ids[1:])&truth
   vals=np.asarray([r+c.pair(u,w) for r,w in zip(make(ids),ids)],dtype=np.float64)
   assert vals.shape==(20,137) and np.isfinite(vals).all()
   assert np.all(vals[:,20]==[t-active[w] for w in ids]) and (vals[:,20]>0).all()
   perm=shuf[j].permutation(20)
   yield key,j,True,(ids,vals,perm)
def sample(s,fit):
 bags=[[],[]];h=[hashlib.sha256() for _ in pools]
 tot=[0,0];eligible=[0,0]
 for key,j,available,row in stream(s,fit):
  if key[2]<dt(9):
   h[j].update(np.array([*key,available,row is not None],dtype='i8').tobytes())
   if row is not None:
    for x in row:h[j].update(x.tobytes())
   if not fit:continue
  tot[j]+=1;eligible[j]+=int(available)
  if row is not None:bags[j].append((key,*row))
 assert tot[0]==tot[1]==eligible[0]
 for j,b in enumerate(bags):
  assert b
  data=[np.stack(x) for x in zip(*b)]
  m,ids,v,o=data
  assert (ids[:,0]==m[:,1]).all()
  assert m[:,2].min()>=dt(3 if fit else 9) and m[:,2].max()<dt(9 if fit else 13)
  d=hashlib.sha256()
  for x in data:d.update(x.tobytes())
  diff=np.any(np.ptp(v[:,:,131:],axis=1)>0,axis=1)
  yield pools[j],data,dict(n=len(b),total=tot[j],eligible=eligible[j],coverage=len(b)/eligible[j],sources=len(set(m[:,0])),targets=len(set(m[:,1])),variation=int(diff.sum()),variable_sources=len(set(m[diff,0])),prefix=h[j].hexdigest(),sample=d.hexdigest())
def design(x,o,k):
 z=x.reshape(-1,137)
 if k in ('G','B','R','T'):return z[:,:dict(G=83,B=127,R=131,T=137)[k]].copy()
 if k=='W':return np.column_stack((z[:,:127],z[:,132]))
 assert k=='S'
 return np.column_stack((z[:,:131],np.take_along_axis(x[:,:,131:],o[:,:,None],axis=1).reshape(-1,6)))
