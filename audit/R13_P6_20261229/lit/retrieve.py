"""Bibliographic snapshot. Run Python 3.10+ with an unused output directory."""
import csv,hashlib,json,re,time,unicodedata
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib import request,parse

TERMS = [
 'risk sensitive learning to rank retrieval baseline risk minimization',
 'safe learning to rank risk aware ranking safe policy improvement',
 'conservative ranking interleaving baseline performance ranking bandits',
 're-ranking recommendation rank displacement constraints individual rank loss',
 'ranking sensitivity score perturbation linear ranking stability top k',
 'fair ranking reranking group bonus score adjustment maximum displacement rank constraints',
 'certified robustness ranking rank change reciprocal rank recommendation',
 'temporal link prediction reciprocal directed links reciprocity communication first contacts',
 'recommendation learning to rank controlled degradation reciprocal rank exposure reranking',
 'constrained ranking utility loss bounds reranking scoring functions',
 'recommendation reranking safe performance risk reciprocal rank degradation',
 'ranking fairness monotonic score boosting rank loss worst case positive group',
 'information retrieval risk robustness query harm baseline query performance prediction',
 'ranked retrieval interpolating scores safe ranking fusion query adaptive',
 'temporal link prediction negative sampling candidate shortcuts history bias',
 'risk control reranking robust ranks trust region constrained recommendation',
]
def lookup(n,db):
 q=TERMS[n]
 oa=db=='OpenAlex'
 params={'search':q,'per_page':20,'select':'id,title,publication_year,doi,authorships'} if oa else {'query.bibliographic':q,'rows':20,'select':'DOI,title,published,author'}
 url=('https://api.openalex.org/works?' if oa else 'https://api.crossref.org/works?')+parse.urlencode(params)
 log=[]
 for i in range(3):
  dt=datetime.now(timezone.utc).isoformat()
  try:
   with request.urlopen(request.Request(url,headers={'User-Agent':'RankAudit/1.0'}),timeout=11) as r: raw=r.read()
   data=json.loads(raw)
   papers=data['results'] if oa else data['message']['items']
   out=[]
   for j,row in enumerate(papers):
    if oa:
     t=row.get('title','') or ''
     d=(row.get('doi') or '').lower().replace('https://doi.org/','')
     year=row.get('publication_year')
     author=(row.get('authorships') or [{}])[0].get('author',{}).get('display_name','') or ''
    else:
     d=(row.get('DOI') or '').lower()
     t=(row.get('title') or [''])[0]
     year=row.get('published',{}).get('date-parts',[[None]])[0][0]
     author=(row.get('author') or [{}])[0].get('family','')
    t=' '.join(re.sub('<.*?>','',t).split())
    out.append([n+1,db,j+1,d,t,year,author])
   log.append([n+1,db,i+1,dt,q,url,'ok',len(out),hashlib.sha256(raw).hexdigest()])
   return log,out
  except Exception as e:
   log.append([n+1,db,i+1,dt,q,url,type(e).__name__+' '+str(getattr(e,'code','')),0,''])
   time.sleep(1+i)
 return log,[]
def clean(t):
 return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',t).lower())
def write(dest,name,head,values):
 with (dest/name).open('x',encoding='utf8',newline='') as h:
  d=csv.writer(h);d.writerow(head.split());d.writerows(values)
def run(dest):
 dest.mkdir(exist_ok=True,parents=True)
 log=[];allpapers=[]
 def getdb(db):
  ans=[]
  for i in range(len(TERMS)):
   r=lookup(i,db)
   ans.append(r)
   print(db,i+1,len(r[1]),flush=True)
   time.sleep(.35)
  return ans
 with ThreadPoolExecutor(2) as ex:
  for block in ex.map(getdb,['Crossref','OpenAlex']):
   for l,x in block:log+=l;allpapers+=x
 write(dest,'queries.csv','topic source attempt utc query url status hits response_sha256',log)
 unique={};uids={};hits=[]
 for n,db,j,d,t,y,a in allpapers:
  name=clean(t)
  key=name+'|'+clean(''.join(a.split()[-1:]))
  uid=(unique.get(d) if d else None) or (unique.get(key) if name else None) or len(uids)+1
  if d:unique[d]=uid
  if name:unique[key]=uid
  if uid not in uids:uids[uid]=[uid,d,y,t,a]
  hits.append([n,db,j,uid,d])
 write(dest,'hits.csv','topic source position work doi',hits)
 write(dest,'works.csv','work doi year title first_author',uids.values())
 print(len(log),len(hits),len(uids))
if __name__=='__main__':
 import sys
 run(Path(sys.argv[1]))
