"""Alternate rank/tie calculation and adjustment check against sealed scores."""
from score import *
import csv,math
def check():
 r=read(R/'stats.json');assert r['lock']==locked()
 for k in ('receipts','tables'):assert hashes(r[k])==r[k]
 def rows(k):
  with (R/(k+'.csv')).open(encoding='utf8') as f:return list(csv.DictReader(f))
 tab=rows('metrics');con=rows('contrasts')
 errors=[];count=0
 for s in sites:
  f=P/(s+'_out.npz')
  assert hashf(f)==read(R/(s+'_score.json'))['file']
  with np.load(f) as d:
   meta=d['meta'];cand=d['candidates'];scores=d['scores'];y=d['metrics'];features=d['features']
  assert len(set(map(tuple,meta)))==len(meta) and all(len(set(a))==20 for a in cand)
  assert (cand[:,0]==meta[:,1]).all() and (cand!=meta[:,0:1]).all()
  assert (features[:,:,-1]<=features[:,:,-5]).all()
  for i,m in enumerate(methods):
   out=[]
   for a in scores[i]:
    positions=np.where(np.sort(a)[::-1]==a[0])[0]+1
    out.append([-math.log(math.fsum(math.exp(float(v-a[0])) for v in a)),np.mean(1./positions)]+[sum(positions<=k)/len(positions) for k in (1,3,10)])
   errors.append(float(np.max(np.abs(y[i]-out))));count+=len(out)
   row=next(z for z in tab if z['site']==s and z['model']==m)
   errors.append(float(np.max(np.abs(np.mean(out,0)-[float(row[k]) for k in metric_names]))))
  for z in con:
   if z['site']!=s:continue
   a,b=[next(xx for xx in tab if xx['site']==s and xx['model']==z[m]) for m in ['left','right']]
   errors.append(abs(float(a[z['metric']])-float(b[z['metric']])-float(z['estimate'])))
 for fam,n in [('primary',24),('secondary',46)]:
  g=sorted((z for z in con if z['family']==fam),key=lambda z:float(z['p']))
  assert len(g)==n
  for i,z in enumerate(g):
   p=min(1.,max((len(g)-j)*float(x['p']) for j,x in enumerate(g[:i+1])))
   errors.append(abs(p-float(z['p_holm'])))
   lo,hi=[float(z['estimate'])+sign*float(z['sd'])*float(r['summary'][fam]['critical']) for sign in (-1,1)]
   errors.extend([abs(lo-float(z['lower'])),abs(hi-float(z['upper']))])
   assert int(z['passed'])==int(lo>0 and p<.05 and float(z['sd'])>0)
 assert max(errors)<1e-10
 save(R/'recheck.json',dict(status='PASS',time=now(),stats=hashf(R/'stats.json'),rows=count,max_abs=max(errors),contrasts=len(con),checks=['hashes','query uniqueness','candidates','shared quote subset','tie enumeration','logp','aggregate contrasts','Holm','interval algebra','pass flags']))
if __name__=='__main__':check()
