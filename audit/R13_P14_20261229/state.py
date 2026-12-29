"""P14 message clock. Access only inserted rows; actor labels are not features."""
from features import *
import bisect
class Clock:
 def __init__(self,meta,vec):
  self.z=meta;self.vec=vec;self.i=0;self.sent=defaultdict(list);self.dates=defaultdict(list)
  self.open=defaultdict(list);self.out=defaultdict(list);self.rec=defaultdict(list)
  self.people=defaultdict(set);self.thread=defaultdict(list);self.responders=defaultdict(set);self.direct=defaultdict(list)
  self.depth=[];self.cache={};self.t=-1
 def advance(self,t):
  if t==self.t:return
  assert t>self.t;self.t=t;self.cache={}
  while self.i<len(self.z) and self.z[self.i,0]<t:
   i=self.i
   time0,u,v,j,r,late,n,qu,ref=self.z[i]
   assert 0<=r<=i and ((j<0 and r==i and v<0) or (0<=j<i and ref and self.z[j,0]<time0 and self.z[j,1]==v and self.z[j,4]==r))
   self.depth.append(0 if j<0 else self.depth[j]+1)
   self.sent[u].append(i);self.dates[u].append(time0);self.people[r].add(u);self.thread[r].append(time0)
   if not ref:self.open[u].append(time0)
   if v>=0 and v!=u:
    self.out[u].append(time0);self.rec[v].append(time0);self.responders[j].add(u);self.direct[j].append(time0)
   self.i+=1
  assert self.i==0 or self.z[self.i-1,0]<t
 def actor(self,u):
  if u in self.cache:return self.cache[u]
  t=self.t
  ids=self.sent[u][bisect.bisect_left(self.dates[u],t-30*day):]
  assert ids and 0<t-self.z[ids[-1],0]<=30*day
  b=[len(d)-bisect.bisect_left(d,t-w) for w in [3600,day,7*day] for d in [self.dates[u],self.rec[u],self.out[u],self.open[u]]]
  roots=[i for i in ids if not self.z[i,8]]
  b+=[len(roots),sum(bool(self.direct[i]) for i in roots),sum(bool(self.direct[i]) for i in ids),t-self.z[roots[-1],0] if roots else 31*day,t-self.rec[u][-1] if self.rec[u] and self.rec[u][-1]>=t-30*day else 31*day]
  x=unit(self.vec[ids].sum(0))
  self.cache[u]=b,x,ids[-1]
  return self.cache[u]
 def pair(self,u,v):
  t=self.t;b,h,_=self.actor(u);c,_,i=self.actor(v)
  ts,a,_,j,r,late,n,qu,ref=self.z[i];assert v==a and a!=u and ts<t
  times=self.thread[r];tt=datetime.fromtimestamp(int(t),timezone.utc)
  m=[tt.hour,tt.weekday()]+b+c+[n,qu,h@self.vec[i],int(u in self.people[r]),len(times),len(self.people[r]),t-times[-1],self.i-bisect.bisect_right(self.z[:,0],ts,0,self.i)]
  role=[1-ref,int(ref==1 and j<0),self.depth[i],ts-self.z[r,0]]
  d=self.direct[i];k=len(d)
  wait=[int(k==0),k,len(self.responders[i]),t-d[0] if k else 31*day,t-d[-1] if k else 31*day,t-ts if k==0 and not ref else 0]
  assert len(m)==44 and (not k or ts<d[0]<=d[-1]<t)
  return m+role+wait
