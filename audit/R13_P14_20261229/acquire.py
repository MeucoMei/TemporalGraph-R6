"""P14. Read public archives via HTTPS to private files, no message contents printed."""
from pathlib import Path
from datetime import datetime,timezone
import calendar,gzip,hashlib,json,urllib.request,time,concurrent.futures,sys
P=Path('private')
urls={'rh':'https://stat.ethz.ch/pipermail/r-help/','fb':'https://lists.freebsd.org/pipermail/freebsd-questions/'}
def sha(x):return hashlib.sha256(x).hexdigest()
def fetch(x):
 s,m=x
 f=P/('%s%02d'%(s,m))
 url=urls[s]+'2010-'+calendar.month_name[m]+'.txt.gz'
 j=f.with_suffix('.json')
 rec=json.loads(j.read_bytes()) if j.exists() else dict(file=f.name,url=url,attempts=[])
 if 'hash' in rec:assert sha(f.read_bytes())==rec['hash'];return rec
 for i in range(12):
  t=datetime.now(timezone.utc).isoformat()
  try:
   with urllib.request.urlopen(url,timeout=22) as res:b=res.read()
   raw=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b
   assert raw.startswith(b'From ') and raw.count(b'Message-ID:')>100
   assert not f.exists()
   with f.open('xb') as h:h.write(b)
   rec.update(hash=sha(b),raw_hash=sha(raw),bytes=len(b),entries=raw.count(b'Message-ID:'))
   rec['attempts'].append([t,'ok']);j.write_text(json.dumps(rec))
   print(f.name,len(b),flush=True);return rec
  except Exception as e:
   rec['attempts'].append([t,type(e).__name__,getattr(e,'code',None)])
   j.write_text(json.dumps(rec))
   if getattr(e,'code',None) in (403,404,429) or isinstance(e,AssertionError):break
   time.sleep(.8)
 print('failed',f.name,rec['attempts'][-1],flush=True)
 return rec
if __name__=='__main__':
 P.mkdir(exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(2) as ex:logs=list(ex.map(fetch,[(s,m) for m in range(1,13) for s in urls]))
 if all('hash' in a for a in logs):
  path=Path('rel/inputs.json')
  if path.exists():assert [(i['file'],i['hash']) for i in logs]==[(i['file'],i['hash']) for i in json.loads(path.read_bytes())]
  else:path.write_bytes((json.dumps(logs,indent=1)+'\n').encode())
