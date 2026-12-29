"""Day-by-day construction with an explicit boundary between historical and query inputs."""
from common import *
base=['src_id','act_id','auto','hr','weekday','order_day']
roles={'u':'u','a':'a','p':'u,a'}
controls=base+[r+'_'+name for r in roles for name in ['views','lag','known','converted','recent','at_risk','rate']]+['u_miss','a_miss']
O=['p_miss','p_days','p_miss_lag','p_share']
V=[r+'_'+name for r in roles for name in ['logtime','longshare','response']]+['vs_user','vs_author']
cols=controls+O+V
def views(c,d):
 assert 8<=d<=28
 files=[f'private/sessions{i:02d}.parquet' for i in range(1,d)]
 c.execute(f"""CREATE OR REPLACE TEMP VIEW past AS SELECT d,u,a,pre,post,ms,react FROM read_parquet({files!r}) WHERE d<{d}""")
 c.execute(f"""CREATE OR REPLACE TEMP VIEW misses AS SELECT * FROM 'private/shows.parquet' WHERE d BETWEEN {d-7} and {d-1}""")
 c.execute(f"""CREATE OR REPLACE TEMP VIEW query AS SELECT d,u,a,room,t,src,act,auto FROM 'private/sessions{d:02d}.parquet' WHERE pre=0""")
def design(c,day):
 # The query relation never contains the exit or engagement fields.
 assert [r[0] for r in c.sql('describe query').fetchall()]==['d','u','a','room','t','src','act','auto']
 assert c.sql(f'select count(*) from query where d<>{day}').fetchone()[0]==0
 assert c.sql(f'select count(*) from past where d>={day}').fetchone()[0]==0
 assert c.sql(f'select count(*) from misses where d not between {day-7} and {day-1}').fetchone()[0]==0
 a=day-7
 joins='';attrs=[];terms=[]
 for r,key in roles.items():
  c.execute(f"""CREATE OR REPLACE TEMP TABLE hist_{r} AS SELECT {key},
  count(*) AS {r}_views, {day}-max(d) AS {r}_lag, sum(pre) AS {r}_known,
  sum((pre=0 and post=1)::int) AS {r}_converted, count(*) filter (where d>={a}) AS {r}_recent,
  count(*) filter (where d>={a} and pre=0) AS {r}_at_risk,
  sum((post=1)::int) filter(where d>={a} and pre=0) / nullif(count(*) filter(where d>={a} and pre=0),0) AS {r}_rate,
  avg(ln(1+ms/1000.)) filter(where d>={a}) AS {r}_logtime,
  avg((ms>=30000)::int) filter(where d>={a}) AS {r}_longshare,
  avg(react) filter(where d>={a}) AS {r}_response
  FROM past GROUP BY {key}""")
  extra=',count(distinct d) p_days,'+str(day)+'-max(d) p_miss_lag' if r=='p' else ''
  c.execute(f"""CREATE OR REPLACE TEMP TABLE lost_{r} AS SELECT {key},sum(n) AS {r}_miss {extra} FROM misses GROUP BY {key}""")
  joins+=f' left join hist_{r} using ({key}) left join lost_{r} using ({key})'
 def fill(x):
  default=99 if x.endswith('_lag') else 0
  return f'coalesce({x},{default})::double as {x}'
 first="""u,a,room,t,cast('0x'||left(sha256(src),6) as bigint) src_id,cast('0x'||left(sha256(act),6) as bigint) act_id,auto,
 hour(t+interval 8 hour) hr,dayofweek(t+interval 8 hour) weekday,d order_day"""
 mid=','.join(fill(x) for x in controls[len(base):]+O[:3]+V[:-2])
 return c.sql(f"""WITH rawdesign AS (SELECT {first},{mid} FROM query {joins})
 select *,p_miss/greatest(1,u_miss) p_share,if(p_recent>0,p_logtime-u_logtime,0) vs_user,
 if(p_recent>0,p_logtime-a_logtime,0) vs_author from rawdesign order by u,a,t,room""").fetchnumpy()
def generate(day):
 c=conn();views(c,day);raw=design(c,day)
 keys=np.column_stack([raw[k].astype(np.int64) for k in ('u','a','t','room')])
 x=np.column_stack([raw[k] for k in cols]).astype('float32')
 assert np.isfinite(x).all() and len(keys)==len(x)
 # Read responses only after the feature matrix is fixed.
 label=c.sql(f"""select u,a,t,room,post,adds,drops from 'private/sessions{day:02d}.parquet' where pre=0 order by u,a,t,room""").fetchnumpy()
 assert np.array_equal(keys,np.column_stack([label[k].astype(np.int64) for k in ('u','a','t','room')]))
 y=label['post'].astype('int8')
 add,drop=[np.ma.filled(label[k],-1) for k in ['adds','drops']]
 assert np.isin(y,[0,1]).all()
 aux=np.column_stack((add,drop)).astype(np.int64)
 c.close()
 return x,keys,y,aux
def run(phase):
 tic=time.perf_counter();start=now();require('shows');require('sessions');require('tests')
 names=[];sizes=[]
 for d in range(8,22) if phase=='train' else range(22,29):
  name=f'day{d:02d}.npz';assert not (Q/name).exists()
  x,m,y,a=generate(d)
  np.savez(Q/name,x=x,m=m,y=y,a=a)
  names.append(name);sizes.append(len(y))
  print(phase,d,len(y),now(),flush=True)
 rec(start,tic,'rows_'+phase,['sessions.json','shows.json','tests.json','design.py'],names,days=sizes,features=cols)
if __name__=='__main__':
 assert sys.argv[1]=='train'
 run('train')
