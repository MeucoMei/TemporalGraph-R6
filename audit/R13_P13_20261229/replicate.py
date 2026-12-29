"""Numerical post-audit. Re-express the 5,000 draws with per-session rather than cell contributions."""
from common import *
def run():
 tic=time.perf_counter();start=now()
 s=read(R/'stats.json')
 assert sha(Q/'out.npz')==read(R/'evaluation.json')['files']['out.npz']
 with np.load(Q/'out.npz') as f:
  y=f['y'];p=f['prob'];md=f['id'];days=f['day']
 with (R/'tests.csv').open(encoding='utf8') as h:rows=list(csv.DictReader(h))
 u,v,b=[np.unique(a,return_inverse=True)[1] for a in [*md.T,days]]
 assert int(np.max(b))==6
 def loss(j):return -np.log(np.where(y==1,p[:,j],1-p[:,j]))
 cols=[]
 for j in [0,1,2,4]:cols.extend([loss(j)-loss(3),(p[:,j]-y)**2-(p[:,3]-y)**2])
 mat=np.array(cols)
 rng=np.random.default_rng(13131)
 rep=[]
 for i in range(0,5000,16):
  n=min(16,5000-i)
  wu=rng.standard_exponential((n,int(u.max()+1)));wv=rng.standard_exponential((n,int(v.max()+1)));wb=rng.standard_exponential((n,7))
  w=wu[:,u]*wv[:,v]*wb[:,b]
  rep.append(mat@(w.T/w.sum(1)))
 sims=np.column_stack(rep)
 se=np.std(sims,axis=1,ddof=1);mean=np.mean(mat,axis=1)
 z=abs(sims-mean[:,None])
 q=sorted((z/se[:,None]).max(0))
 rank=(len(q)-1)*.95;l=int(rank);crit=q[l]+(q[l+1]-q[l])*(rank-l)
 err=[abs(crit-s['critical'])]
 for j,row in enumerate(rows):
  pv=(1+int(np.sum(z[j]>=abs(mean[j]))))/5001
  err.extend([abs(pv-float(row['p'])),abs(se[j]-float(row['sd'])),abs(mean[j]-float(row['gain']))])
 assert max(err)<1e-9
 dump(R/'replicate.json',dict(status='PASS',start=start,end=now(),seconds=time.perf_counter()-tic,source=hashes(['stats.json','replicate.py','tests.csv','evaluation.json']),draws=5000,session_weights=True,maximum_error=max(err)))
 print(max(err),now())
if __name__=='__main__':run()
