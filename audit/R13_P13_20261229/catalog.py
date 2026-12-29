"""Public schema and release checks. HTTP logs contain no redirect credentials."""
from pathlib import Path as P
import json,urllib.request as req,hashlib,time,datetime as dt,concurrent.futures as cf
sources={'m3':'https://huggingface.co/api/datasets/imgkkk2004/KuaiLive-M3/tree/main','m3desc':'https://huggingface.co/datasets/imgkkk2004/KuaiLive-M3/raw/main/README.md','m3site':'https://imgkkk574.github.io/KuaiLive-M3/','kr':'https://zenodo.org/api/records/10439422','rf':'https://raw.githubusercontent.com/RecFlow-ICLR/RecFlow/main/README.md','krdocs':'https://raw.githubusercontent.com/chongminggao/KuaiRand/main/README.md','live':'https://imgkkk574.github.io/KuaiLive/','rftree':'https://huggingface.co/api/datasets/qi6776/Recflow/tree/main/recflow','rfsrc':'https://rec.ustc.edu.cn/share/f8e5adc0-2e57-11ef-bea5-3b4cac9d110e','krfile':'https://zenodo.org/records/10439422/files/KuaiRand-Pure.tar.gz','m3head':'https://huggingface.co/datasets/imgkkk2004/KuaiLive-M3/resolve/main/live_interaction.csv'}
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def sha(x):return hashlib.sha256(x).hexdigest()
def get(pair):
 key,url=pair
 path=P('private')/key;log=path.with_suffix('.receipt')
 reply=dict(key=key,url=url,attempts=[])
 if log.exists():
  reply=json.loads(log.read_bytes())
  if 'sha256' in reply:assert sha(path.read_bytes())==reply['sha256'];return reply
 for i in range(12):
  at=now()
  try:
   headers={'User-Agent':'DataAudit/1.0'}
   if key=='m3head':headers['Range']='bytes=0-4095'
   with req.urlopen(req.Request(url,headers=headers),timeout=22) as r:
    if key=='m3head':raw=r.read(4096).split(b'\n')[0]
    else:raw=r.read(200000000);assert len(raw)<200000000
    status=r.status
   assert raw
   if key in ['kr','m3','rftree']:json.loads(raw)
   if key=='krfile':assert hashlib.md5(raw).hexdigest()=='0820331067a3784d9691136f772b35a7'
   if key=='m3head':assert b'user_id' in raw
   path.write_bytes(raw)
   reply.update(sha256=sha(raw),bytes=len(raw))
   reply['attempts'].append([at,status]);log.write_text(json.dumps(reply))
   print(key,status,len(raw),flush=True);return reply
  except Exception as e:
   code=getattr(e,'code',0)
   reply['attempts'].append([at,type(e).__name__,code]);log.write_text(json.dumps(reply))
   if code in [401,403,404,429,451]:break
   time.sleep(1.2)
 print(key,'inaccessible',reply['attempts'][-1],flush=True);return reply
if __name__=='__main__':
 P('private').mkdir(exist_ok=True)
 with cf.ThreadPoolExecutor(3) as pool:result=list(pool.map(get,sources.items()))
 with open('rel/catalog.json','x',encoding='utf8',newline='\n') as f:f.write(json.dumps(result,indent=1)+'\n')
