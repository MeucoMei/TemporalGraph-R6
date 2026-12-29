"""Reacquire archived messages into a private directory. Preserve failed attempts."""
from pathlib import Path
from datetime import datetime,timezone
import calendar,gzip,hashlib,json,urllib.request,time,concurrent.futures
P=Path
def sha(x):return hashlib.sha256(x).hexdigest()
def fetch(spec):
 site,m=spec
 url=('https://lists.ubuntu.com/archives/ubuntu-users/2010-'+calendar.month_name[m]+'.txt.gz' if site=='ub' else 'https://mail.python.org/pipermail/python-list/2010-'+calendar.month_name[m]+'.txt')
 f=P('private')/('%s%02d'%(site,m))
 h=f.with_suffix('.json')
 rec=json.loads(h.read_text()) if h.exists() else dict(file=f.name,url=url,attempts=[])
 if 'hash' in rec:assert sha(f.read_bytes())==rec['hash'];return rec
 for i in range(14):
  t=datetime.now(timezone.utc).isoformat()
  try:
   with urllib.request.urlopen(url,timeout=30) as r:data=r.read()
   raw=gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data
   assert raw.startswith(b'From ') and raw.count(b'Message-ID:')>100
   rec.update(hash=sha(data),raw_hash=sha(raw),bytes=len(data))
   f.write_bytes(data)
   rec['attempts'].append([t,'OK']);h.write_text(json.dumps(rec))
   print(f.name,len(data),flush=True);return rec
  except Exception as e:
   rec['attempts'].append([t,type(e).__name__,getattr(e,'code',None)])
   h.write_text(json.dumps(rec));time.sleep(1)
 raise ValueError(f.name)
if __name__=='__main__':
 P('private').mkdir(exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(2) as pool:
  logs=list(pool.map(fetch,[(s,m) for m in range(1,13) for s in ('py','ub')]))
 if not P('rel/inputs.json').exists():P('rel/inputs.json').write_bytes((json.dumps(logs,indent=1)+'\n').encode())
 else:assert [(x['file'],x['hash']) for x in logs]==[(x['file'],x['hash']) for x in json.loads(P('rel/inputs.json').read_text())]
