"""Pinned author repository, resumable downloads. No request parameters or identifiers logged."""
import pathlib,os,hashlib,datetime,json,requests,time,concurrent.futures
P=pathlib.Path
D=P(os.environ['P13_INPUT'])
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def fetch(o):
 name=o['path'];p=D/name;n=o['size'];k=0
 log=D/(name+'.log')
 def record(**kw):
  with log.open('a',encoding='utf-8',newline='\n') as h:h.write(json.dumps(dict(time=now(),**kw))+'\n')
 url='https://huggingface.co/datasets/imgkkk2004/KuaiLive-M3/resolve/'+manifest['revision']+'/'+name
 sess=requests.Session();tic=time.monotonic()
 while (a:=p.stat().st_size if p.exists() else 0)<n:
  stop=min(a+67108864,n)-1
  if k>=30:raise RuntimeError(name+' repeated network error')
  try:
   with sess.get(url,headers={'Range':f'bytes={a}-{stop}','Accept-Encoding':'identity'},stream=True,timeout=(18,50)) as r:
    if r.status_code!=206:
     record(at=a,status=r.status_code)
     if r.status_code in [401,403,404,429]:raise RuntimeError('unavailable')
     raise ValueError
    if r.headers.get('Content-Range')!=f'bytes {a}-{stop}/{n}':raise RuntimeError('range')
    with p.open('ab') as h:
     assert h.tell()==a
     for b in r.iter_content(262144):h.write(b)
   assert p.stat().st_size==stop+1
   k=0;record(at=a,received=stop-a+1)
   print(name,stop+1,n,round((stop+1)/1e6/(time.monotonic()-tic),2),flush=True)
  except (requests.RequestException,ValueError) as e:
   k+=1;record(at=a,error=type(e).__name__)
   time.sleep(min(5,k*.6))
 assert p.stat().st_size==n and sha(p)==o['sha256']
 record(verified=o['sha256'])
 print(name,'PASS',now(),flush=True)
if __name__=='__main__':
 manifest=json.loads(P('rel/m3.json').read_bytes())
 D.mkdir(exist_ok=True,parents=True)
 with concurrent.futures.ThreadPoolExecutor(2) as ex:list(ex.map(fetch,manifest['files']))
