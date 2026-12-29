"""Private offline reconstruction. Run from the directory containing rel and private."""
import re,email,email.utils,calendar,hashlib,time,sys,platform,json,gzip
from datetime import datetime,timezone
from collections import Counter,defaultdict,deque
from pathlib import Path
from itertools import groupby
import scipy,numpy as np
from scipy import sparse
R=Path('rel');P=Path('private')
def now():return datetime.now(timezone.utc).isoformat()
def hashf(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,x):
 with p.open('x',encoding='utf8',newline='\n') as f:f.write(json.dumps(x,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
def hashes(names):return {k:hashf(R/k) for k in names}
sites=['rh','ce']
day=86400
def dt(m):return int(datetime(2010 if m!=13 else 2011,m if m!=13 else 1,1,tzinfo=timezone.utc).timestamp())
stop=set("the this and are that for you not can was with your from have but all they would what will into could our one how about who when where why then there any out which here other also some been just had were because than these those did does has like such only should each list mail mailing users python ubuntu wrote thanks regards new use using used them their his her get more may very same way don much well time want make need see think know say got too now some over under before after first even its most else between through quite works please".split())
token=re.compile(r'\b[a-z]{3,24}\b')
def body(msg):
 txt=[];quoted=[];q=0
 for part in msg.walk():
  if part.get_content_type()!='text/plain' or part.get_content_disposition()=='attachment':continue
  raw=part.get_payload(decode=True) or b''
  for l in raw.decode('utf-8','replace').splitlines():
   if l.strip() in ('--','___') or re.match(r'^\s*[-_]{5,}',l):break
   if re.search(r'(?i)(wrote|writes|said|schrieb|sent|original message)\s*:?\s*$|^(date|from|to|subject|cc|on .{0,180} at .{0,100}):',l.strip()):continue
   quote=bool(re.match(r'^\s*(?:[\w.]{0,10}[>|])',l))
   l=re.sub(r'(?i)(?:\S+@\S+|(?:https?://|www\.)\S+|\b\S+ at \S+\.\S+)', ' ',l.lower())
   words=token.findall(l)
   if quote:quoted.extend(words)
   else:
    if words and '?' in l:q=1
    txt.extend(words)
 return txt,quoted,q
def shingles(words):return {tuple(words[i:i+5]) for i in range(len(words)-4)}
sep=re.compile(br'(?m)^From [^\n]+?(\w{3} \w{3} +\d+ [\d:]+ \d{4})\n')
def parts(site,counts):
 assert hashf(R/'centos.json')=='1d0cf7d98ae585185c40aa950264da0532cefb3c30a6698d4fa804a86cb27cf5'
 seen=set();addresses={};hi=0
 for spec in read(R/'centos.json'):
  if spec['file'][:2]!=site:continue
  m=int(spec['file'][2:]);f=P/spec['file'];assert hashf(f)==spec['hash']
  data=gzip.decompress(f.read_bytes()) if f.read_bytes()[:2]==b'\x1f\x8b' else f.read_bytes()
  assert hashlib.sha256(data).hexdigest()==spec['raw_hash']
  z=sep.split(data);assert not z[0]
  for stamp,b in zip(z[1::2],z[2::2]):
   counts['total']+=1
   msg=email.message_from_bytes(b)
   def ids(h):return re.findall(r'<([^<>\s]+)>',' '.join(map(str,msg.get_all(h,[]))))
   mid=ids('Message-ID')
   if len(mid)!=1:counts['id_drop']+=1;continue
   mid=mid[0]
   if mid in seen:counts['duplicate']+=1;continue
   seen.add(mid)
   a=str(msg.get('From','')).split(' (')[0].strip().lower().replace(' at ','@')
   if len(msg.get_all('From',[]))!=1 or not re.fullmatch(r'[^\s@,()<>]+@[^\s@,()<>]+',a):counts['sender_drop']+=1;continue
   try:
    tt=email.utils.parsedate_to_datetime(str(msg['Date']))
    if tt.tzinfo is None:raise ValueError
    t=int(tt.timestamp());st=calendar.timegm(time.strptime(stamp.decode(),'%a %b %d %H:%M:%S %Y'))
    if not(dt(m)-2*day<=st<dt(m+1)+2*day and abs(t-st)<=day):raise ValueError
   except (ValueError,OverflowError,TypeError,OSError):counts['clock_drop']+=1;continue
   late=t<hi;hi=max(hi,t)
   if late:counts['late']+=1
   u=addresses.setdefault(a,len(addresses))
   via=ids('In-Reply-To') if 'In-Reply-To' in msg else ids('References')[-1:]
   parent=via[0] if len(via)==1 else ''
   counts['valid']+=1;counts['actors']=len(addresses)
   words,quoted,q=body(msg)
   yield hi,u,mid,parent,late,words,quoted,q,int('In-Reply-To' in msg or 'References' in msg)
def convert(site):
 start=now();tic=time.perf_counter();counts=Counter();posts={};records=[];docs=[];quotes={};df=Counter()
 for t,it in groupby(parts(site,counts),lambda z:z[0]):
  batch=list(it);pending={}
  for _,u,mid,ref,late,w,quo,q,header in batch:
   i=len(records);j=posts.get(ref,-1)
   v,root=(-1,i) if j<0 else (records[j][1],records[j][4])
   if j>=0:
    assert records[j][0]<t
    counts['parent']+=1
    if v!=u:counts['edge']+=1
    overlap=shingles(quo)&shingles(docs[j])
    if overlap:quotes[i]=overlap
   elif ref:counts['unresolved']+=1
   records.append((t,u,v,j,root,int(late),len(w),q,header))
   docs.append(w);pending[mid]=i
   if t<dt(3):df.update(set(w)-stop)
  posts.update(pending)
 meta=np.asarray(records,np.int64);assert (np.diff(meta[:,0])>=0).all()
 nw=int(sum(meta[:,0]<dt(3)));counts['warm']=nw
 vocab={w:i for i,w in enumerate(sorted((w for w,n in df.items() if 5<=n<=.4*nw),key=lambda w:(-df[w],w))[:6000])}
 counts['vocab']=len(vocab)
 def tfidf(doc):
  return [(vocab[w],(1+np.log(n))*(1+np.log((1+nw)/(1+df[w])))) for w,n in Counter(doc).items() if w in vocab]
 ix=[];a=[];ptr=[0]
 for d in docs:
  for k,z in tfidf(d):ix.append(k);a.append(z)
  ptr.append(len(ix))
 del docs
 x=sparse.csr_matrix((a,ix,ptr),shape=(len(records),len(vocab)))
 x=x.multiply((1/np.maximum(1e-12,np.sqrt(x.multiply(x).sum(axis=1).A1)))[:,None]).tocsr()
 h=x[:nw]
 rng=np.random.default_rng(12201+sites.index(site))
 q=np.linalg.qr(h@rng.standard_normal((h.shape[1],80)),mode='reduced')[0]
 for _ in range(2):q=np.linalg.qr(h@(h.T@q),mode='reduced')[0]
 basis=np.linalg.svd(q.T@h,full_matrices=False)[2][:64].T
 vec=x@basis;vec/=np.maximum(1e-12,np.linalg.norm(vec,axis=1)[:,None])
 assert vec.shape==(len(records),64) and np.isfinite(vec).all()
 counts['empty']=int(sum(np.linalg.norm(vec,axis=1)==0))
 # assign local ids to quoted parent fragments in order of first observation
 cmap={};ls=[]
 for i,ss in quotes.items():
  for w in sorted(ss):ls.append((i,cmap.setdefault(w,len(cmap))))
 qa=np.array(ls,dtype=np.int64).reshape(-1,2)
 f=P/(site+'_input.npz');assert not f.exists()
 np.savez(f,meta=meta,vec=vec,quotes=qa)
 result=dict(start=start,end=now(),seconds=time.perf_counter()-tic,site=site,counts=counts,code=hashes(['archive_ce.py','centos.json','protocol.md','supplement.md']),basis=hashlib.sha256(basis.tobytes()).hexdigest(),data=hashf(f),python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__)
 save(R/(site+'_archive.json'),result)
 print(site,counts,flush=True)
if __name__=='__main__':
 for s in ['ce']:
  if len(sys.argv)==1 or s==sys.argv[1]:convert(s)
