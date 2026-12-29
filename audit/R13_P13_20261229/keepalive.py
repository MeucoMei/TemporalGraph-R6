"""Resume a local partial transfer via non-overlapping, verified HTTP ranges."""
from download import *
import threading
from collections import Counter
lock=threading.Lock()
local=threading.local()
def worker():
 local.sess=requests.Session()
def record(**kw):
 with lock:
  with (D/'ranges.jsonl').open('a',encoding='utf8',newline='\n') as h:h.write(json.dumps(dict(time=now(),**kw))+'\n')
def segment(job):
 path,a,end=job
 url='https://huggingface.co/datasets/imgkkk2004/KuaiLive-M3/resolve/'+meta['revision']+'/'+path
 file=D/path;n=specs[path]['size'];idx=a
 with file.open('r+b',buffering=0) as h:
  for attempt in range(90):
   if idx>=end:break
   try:
    with local.sess.get(url,headers={'Range':f'bytes={idx}-{end-1}','Accept-Encoding':'identity'},stream=True,timeout=(12,34)) as r:
     if r.status_code!=206:
      record(file=path,index=idx,status=r.status_code)
      if r.status_code in (401,403,404,429):raise RuntimeError('unavailable')
      raise ValueError
     assert r.headers['Content-Range']==f'bytes {idx}-{end-1}/{n}'
     h.seek(idx)
     for block in r.iter_content(131072):
      assert idx+len(block)<=end
      assert h.write(block)==len(block)
      idx+=len(block)
    assert idx==end
   except (requests.RequestException,ValueError) as e:
    record(file=path,index=idx,error=type(e).__name__)
    time.sleep(min(2,.15*attempt+.3))
  assert idx==end
 record(file=path,begin=a,end=end)
 return end-a
if __name__=='__main__':
 meta=json.loads(P('rel/m3.json').read_bytes());specs={o['path']:o for o in meta['files']}
 starting=D/'start.json';log=D/'ranges.jsonl'
 if not starting.exists():
  assert not log.exists()
  init={p:(D/p).stat().st_size if (D/p).exists() else 0 for p in specs}
  starting.write_text(json.dumps(init))
 else:init=json.loads(starting.read_bytes())
 done=set()
 if log.exists():
  for line in log.read_text().splitlines():
   x=json.loads(line)
   if 'end' in x:done.add((x['file'],x['begin'],x['end']))
 jobs=[];B=16777216
 for p in reversed(specs):
  if not (D/p).exists():(D/p).touch()
  for i in range(init[p],specs[p]['size'],B):
   j=(p,i,min(i+B,specs[p]['size']))
   if j not in done:jobs.append(j)
 total=sum(init.values())+sum(b-a for _,a,b in done);tic=time.monotonic();prev=total
 print('start',now(),total,len(jobs),flush=True)
 with concurrent.futures.ThreadPoolExecutor(10,initializer=worker) as ex:
  for f in concurrent.futures.as_completed([ex.submit(segment,j) for j in jobs]):
   total+=f.result()
   print(now(),total,round((total-prev)/1e6/(time.monotonic()-tic),3),flush=True)
 for p,o in specs.items():
  assert sha(D/p)==o['sha256']
  record(file=p,verified=o['sha256'])
  print(p,'PASS',flush=True)
