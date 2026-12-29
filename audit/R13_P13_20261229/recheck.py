"""Alternate grouped threshold scores, daily risk set checks and aggregation."""
from evaluate import *
def rows(name):
 with (R/name).open(encoding='utf8') as h:return list(csv.DictReader(h))
def independent_auc_ap(y,p):
 _,ix,n=np.unique(p,return_inverse=True,return_counts=True)
 pos=np.bincount(ix,weights=y)
 neg=n-pos
 auc=np.dot(pos,neg.cumsum()-neg/2)/(pos.sum()*neg.sum())
 ap=np.dot(pos[::-1],pos[::-1].cumsum()/n[::-1].cumsum())/pos.sum()
 return auc,ap
def verify():
 st=now();tic=time.perf_counter();s=read(R/'stats.json')
 assert s['lock']==locked()==require('evaluation')['lock']
 assert hashes(s['source'])==s['source']
 assert read(R/'fits.json')['end']<read(R/'lock.json')['time']<read(R/'evaluation.json')['start']<read(R/'evaluation.json')['end']<s['start']
 assert sum(z['n'] if isinstance(z['n'],int) else int(z['n']) for z in rows('groups.csv')[:4])==s['rows']
 require('rows_test')
 with np.load(Q/'out.npz') as f:
  y,p=f['y'],f['prob'];ids=f['id'];days=f['day']
  assert np.all((y==0)|(y==1))
 err=[];perf=rows('metrics.csv')
 for i,m in enumerate(names):
  z=perf[i];assert z['model']==m
  a=p[:,i];auc,ap=independent_auc_ap(y,a)
  for key,v in [('roc_auc',auc),('average_precision',ap),('logloss',-np.mean(np.log(np.where(y==1,a,1-a)))),('brier',np.mean((a-y)**2)),('mean_p',np.mean(a))]:
   err.append(abs(v-float(z[key])))
 out=sorted(rows('tests.csv'),key=lambda r:float(r['p']))
 assert len(out)==8
 for i,t in enumerate(out):
  dif=float(perf[names.index(t['control'])][t['metric']])-float(perf[3][t['metric']])
  err.append(abs(dif-float(t['gain'])))
  adj=min(1,max(float(z['p'])*(8-j) for j,z in enumerate(out[:i+1])))
  err.append(abs(adj-float(t['p_holm'])))
  for sign,k in [(-1,'sim_lower'),(1,'sim_upper')]:err.append(abs(float(t[k])-(dif+sign*float(t['sd'])*s['critical'])))
  assert int(t['passed'])==int(adj<.05 and float(t['sim_lower'])>0 and float(t['sd'])>0)
 assert max(err)<1e-10
 # Recheck all day keys and previous-only data counts from independent SQL.
 c=conn();count=0;start_idx=0;errx=[]
 for d in range(8,29):
  with np.load(Q/f'day{d:02d}.npz') as f:
   x,m,y0=f['x'],f['m'],f['y']
  past=[f'private/sessions{i:02d}.parquet' for i in range(1,d)]
  z=c.sql(f"""WITH edges AS (select u,a,count(*) n,sum(if(pre=1 or post=1,1,0)) known,
  sum(if(d>={d-7},1,0)) recent from read_parquet({past!r}) group by u,a),
  lost as (select u,a,sum(n) shown from 'private/shows.parquet' where d>={d-7} and d<{d} group by u,a)
  select u,a,t,room,post,coalesce(n,0) n,coalesce(known,0) known,coalesce(recent,0) recent,coalesce(shown,0) shown
  from 'private/sessions{d:02d}.parquet' left join edges using(u,a) left join lost using(u,a)
  where pre=0 order by u,a,t,room""").fetchnumpy()
  assert np.array_equal(m,np.column_stack([z[k].astype(np.int64) for k in ['u','a','t','room']]))
  assert np.array_equal(y0,z['post'])
  for k,key in [('n','p_views'),('recent','p_recent'),('shown','p_miss')]:assert np.array_equal(z[k],x[:,cols.index(key)])
  assert np.array_equal(z['known'],x[:,cols.index('p_known')]+x[:,cols.index('p_converted')])
  if d>=22:
   sl=slice(start_idx,start_idx+len(x));start_idx+=len(x)
   assert np.array_equal(ids[sl],m[:,:2]) and np.array_equal(y[sl],y0) and (days[sl]==d).all()
  count+=len(x)
 assert start_idx==len(y)
 c.close()
 dump(R/'recheck.json',dict(start=st,end=now(),seconds=time.perf_counter()-tic,stats=sha(R/'stats.json'),max_error=max(err),status='PASS',audit_sessions=count,evaluations=len(y),scores=len(y)*len(names),checks=['hash and lock order','complete query identity','previous dyad counts','earlier follow state','prior negative displays','labels','tie-group AUC and AP','loss and Brier','family adjustment','simultaneous interval algebra']))
 print(now(),'checks PASS',count,len(y),max(err))
if __name__=='__main__':verify()
