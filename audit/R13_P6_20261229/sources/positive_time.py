from pathlib import Path
import zipfile,numpy as np,hashlib,io,json,datetime
h=lambda b:hashlib.sha256(b).hexdigest()
def utc(t):return datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat()
R={}
for p in sorted(Path('.').glob('ia-*.zip')):
 with zipfile.ZipFile(p) as z:
  n=p.stem+'.edges';b=z.read(n)
 a=np.loadtxt(io.BytesIO(b),comments='%',dtype='i8');assert a.shape[1]==4 and (a[:,2]==1).all()
 m=len(a);zero=int((a[:,3]==0).sum());a=a[a[:,3]>0];v0=len(np.unique(a[:,:2]));a=a[a[:,0]!=a[:,1]]; a=a[np.argsort(a[:,3],kind='stable')];s,d,_,t=a.T;N=len(s)
 vs=[int(np.searchsorted(t,t[int(N*w)],side='right')) for w in (.7,.85)]
 f=np.zeros(3,dtype=int);senders=[set() for _ in range(3)]
 seen=set();src=set();dst=set()
 for i,j in zip(np.r_[0,np.flatnonzero(np.diff(t))+1],np.r_[np.flatnonzero(np.diff(t))+1,N]):
  cur=set(zip(s[i:j],d[i:j]));idx=int(np.searchsorted(vs,i,side='right'))
  for u,v in cur:
   if u in src and v in dst and (u,v) not in seen:
    f[idx]+=1;senders[idx].add(u)
  seen|=cur;src.update(s[i:j]);dst.update(d[i:j])
 row=dict(url='https://nrvis.com/download/data/dynamic/'+p.name,sha=h(p.read_bytes()),member=n,member_sha=h(b),rows=m,raw_nodes=v0,invalid_timestamp=zero,loops=m-N-zero,clean=N,clean_nodes=len(src|dst),times=len(np.unique(t)),min=utc(int(t[0])),max=utc(int(t[-1])),split='right of zero-based index floor(n*fraction)',n_events=[vs[0],vs[1]-vs[0],N-vs[1]],warm_first_role_unique=f.tolist(),warm_senders=list(map(len,senders)))
 R[p.stem]=row;print(row)
Path('positive_time.json').write_text(json.dumps(R,indent=2),encoding='utf8')
