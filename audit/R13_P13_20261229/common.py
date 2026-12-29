from pathlib import Path as P
import os,json,hashlib,datetime as dt,csv,time,sys,platform,duckdb
import numpy as np
R=P('rel');D=P(os.environ['P13_INPUT']);Q=P('private')
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(p):
 with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def dump(p,z):
 with p.open('x',encoding='utf8',newline='\n') as h:h.write(json.dumps(z,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
def read(p):return json.loads(p.read_bytes())
def hashes(names,where=R):return {s:sha(where/s) for s in names}
def table(f,rows):
 with (R/f).open('x',encoding='utf8',newline='') as h:
  w=csv.DictWriter(h,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def check_file(i):
 assert sha(R/'m3.json')=='295e306ad4d60730ac64c7b65859b5c452c03e97e4544f1ecee4b357cb013eda'
 rec=read(R/'m3.json')['files'][i];f=D/rec['path']
 assert f.stat().st_size==rec['size'] and sha(f)==rec['sha256']
 return f.as_posix()
def conn():
 c=duckdb.connect()
 c.execute("SET threads=2;SET memory_limit='850MB'; SET temp_directory='temp/dbtmp'; SET preserve_insertion_order=false; SET TimeZone='UTC'")
 return c
def rec(start,tic,name,source,files,**kw):
 dump(R/(name+'.json'),dict(start=start,end=now(),seconds=time.perf_counter()-tic,python=platform.python_version(),duckdb=duckdb.__version__,numpy=np.__version__,code=hashes(['m3.json','common.py','protocol.md','supplement.md']+source),files=hashes(files,Q),**kw))
def cohort(c,src):
 # No learned mapping. First byte <16 iff first hex digit is zero.
 c.execute("CREATE TEMP TABLE sample AS SELECT DISTINCT user_id AS uid FROM "+src+" WHERE user_id > 0")
 ids=c.sql('select uid from sample order by 1').fetchnumpy()['uid']
 us=[int(i) for i in ids if hashlib.sha256(('P13S/'+str(i)).encode()).digest()[0]<16]
 c.execute("DELETE FROM sample WHERE NOT starts_with(sha256('P13S/' || CAST(uid AS VARCHAR)), '0')")
 assert c.sql('select uid from sample order by 1').fetchnumpy()['uid'].tolist()==us
 return len(ids),len(us)
def require(receipt):
 a=read(R/(receipt+'.json'));assert hashes(a['code'])==a['code'] and hashes(a['files'],Q)==a['files']
 return a
