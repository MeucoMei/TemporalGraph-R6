"""Parse timing headers only. No imputation and no outcome computation."""
from archive import *
from email.parser import BytesHeaderParser
def check(raw):
 a=sep.split(raw);z=Counter(entries=len(a)//2)
 for s,x in zip(a[1::2],a[2::2]):
  msg=BytesHeaderParser().parsebytes(x)
  try:
   tt=email.utils.parsedate_to_datetime(str(msg['Date']))
   if tt.tzinfo is None:z['unqualified']+=1;continue
   z['zone']+=1
   z['near']+=int(abs(tt.timestamp()-calendar.timegm(time.strptime(s.decode(),'%a %b %d %H:%M:%S %Y')))<=day)
  except Exception:z['error']+=1
 return dict(z)
if __name__=='__main__':
 rows={}
 for x in read(R/'inputs.json'):
  b=(P/x['file']).read_bytes()
  assert hashlib.sha256(b).hexdigest()==x['hash']
  raw=gzip.decompress(b) if b[:2]==b'\x1f\x8b' else b
  assert hashlib.sha256(raw).hexdigest()==x['raw_hash']
  rows[x['file']]=check(raw)
 cnt=Counter()
 assert not list(parts('fb',cnt))
 print(cnt)
 save(R/'clock.json',dict(time=now(),files=rows,fb_counter=cnt,source=hashes(['archive.py','clockcheck.py','inputs.json']),log='601435549c5c0fdede4438b207636bb89f6934ff2f379313e85efacadef5b9b7',error='IndexError empty meta in convert(fb)',status='BLOCKED_UNQUALIFIED_CLOCK'))
