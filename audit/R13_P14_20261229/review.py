"""Independent replay of response indicators, top-50 eligibility, ranks and interval arithmetic."""
from stats import *
def review(s):
 z,x,q=read_input(s)
 a=z[:,0]
 idx=defaultdict(list);answers=defaultdict(list);adj=defaultdict(dict);same=defaultdict(set)
 for i,(t,u,v,j,r,late,n,qu,head) in enumerate(z):
  idx[u].append((int(t),i))
  if v>=0 and v!=u:
   adj[u].setdefault(v,t);adj[v].setdefault(u,t)
   same[(u,t)].add(v);answers[j].append((t,u))
 ct=Counter()
 for p in pools:
  with np.load(P/(s+'_'+p+'_out.npz')) as f:
   m=f['meta'];ids=f['ids'];wait=f['waiting'];r=f['role'];age=f['age']
   for sc,y in zip(f['scores'],f['metrics']):
    for line,target in zip(sc,y):
     v=sorted(line,reverse=True)
     ks=[i+1 for i,n in enumerate(v) if n==line[0]]
     expected=[line[0]-np.logaddexp.reduce(line),sum(1/k for k in ks)/len(ks)]+[sum(k<=j for k in ks)/len(ks) for j in (1,3,10)]
     assert np.max(np.abs(expected-target))<1e-8
    ct['rank_rows']+=len(sc)
   for l,(u,v,t) in enumerate(m):
    assert adj[u][v]==t and v in same[(u,t)] and ids[l,0]==v
    assert len(set(ids[l]))==20 and not set(ids[l,1:])&same[(u,t)]
    if p=='recent':
     end=np.searchsorted(a,t);beg=np.searchsorted(a,t-30*day)
     last=dict(zip(z[beg:end,1],a[beg:end]))
     top=sorted((w for w in last if w!=u and adj[u].get(w,t)>=t),key=lambda w:(-last[w],w))[:50]
     assert set(ids[l])<=set(top);ct['top50']+=1
    for j,w in enumerate(ids[l]):
     assert u!=w and adj[u].get(w,t)>=t
     ts,i=idx[w][bisect.bisect_left(idx[w],(t,-1))-1]
     assert 0<t-ts<=30*day and age[l,j]==t-ts
     vals=[(b,c) for b,c in answers[i] if b<t]
     op=int(not z[i,8]);assert r[l,j,0]==op
     k=len(vals)
     assert wait[l,j].tolist()==[int(not k),k,len(set(h[1] for h in vals)),t-vals[0][0] if k else 31*day,t-vals[-1][0] if k else 31*day,t-ts if op and not k else 0]
     ct['checked_candidates']+=1
 return ct
def run_review():
 start=now();tic=time.perf_counter();st=read(R/'stats.json');assert st['lock']==locked()
 c={s:review(s) for s in active_sites}
 save(R/'review.json',dict(start=start,end=now(),seconds=time.perf_counter()-tic,stats=hashf(R/'stats.json'),code=hashf(R/'review.py'),counts=c,status='PASS'))
 print(c)
if __name__=='__main__':run_review()
