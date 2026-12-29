"""P9 public literature retrieval. Python 3.10+, pass an UNUSED output directory."""
import csv,hashlib,json,re,time,unicodedata,sys
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib import request,parse

TERMS = ['robust ranking policy improvement expected reciprocal rank loss baseline', 'safe ranking learning to rank baseline risk sensitive tradeoff', 'safe policy improvement baseline regret robust action selection', 'query performance prediction selective reranking risk', 'risk-sensitive evaluation search rankers query effectiveness', 'risk averse ranking systems lower confidence bounds', 'robust learning to rank uncertainty top k ranking regret', 'worst case expected utility randomized ranking probability uncertainty', 'distributionally robust optimization ranking exposure fairness', 'predict then optimize ranking regret guarantees perturbation', 'fairness ranking under uncertainty stochastic utility maximization', 'constrained ranking utility exposure tradeoff frontier', 'fair ranking exposure individual prefix feasibility', 'marginal inclusion probabilities top k stochastic ranking', 'safe re-ranking confidence risk baseline ranker performance', 'multiobjective ranking probability ranking principle personalized utility', 'exposure fairness robust merit uncertainty top k individual', 'price of fairness in rankings regret cost', 'risk budget optimization distributionally robust assignment', 'candidate set selection recommendation opportunity cost net gain', 'ranking robustness linear fractional optimization probability box constraints', 'maxmin fair ranking uncertain selection randomized regret', 'minimax ranking distributionally robust selection intervals ranking', 'adaptive per query risk rerank utility gains', 'risk controlled ranking prediction prediction sets conformal', 'ranking calibration score temperature scaling listwise reciprocal rank', 'temporal link prediction reciprocity first time edge bias', 'social link prediction reciprocity new link recommendations ranking', 'temporal link prediction inductive evaluation directed memory baseline', 'stochastic ranking allocation fairness through two stage retrieval', 'uncertainty aware ranking expected reciprocal rank robust optimization', 'selective prediction benefits risk of harmful prediction overrides', 'risk-sensitive retrieval selective query expansion tradeoff effectiveness', 'conditional value at risk fair ranking information retrieval', 'exposure fairness merit uncertainty robust randomized allocation', 'individual group fair ranking recommendation heterogeneous constraints']
def lookup(n,db):
 q=TERMS[n];oa=db=='OpenAlex'
 params={'search':q,'per_page':25,'select':'id,title,publication_year,doi,authorships'} if oa else {'query.bibliographic':q,'rows':25,'select':'DOI,title,published,author'}
 url=('https://api.openalex.org/works?' if oa else 'https://api.crossref.org/works?')+parse.urlencode(params)
 log=[]
 for i in range(3):
  dt=datetime.now(timezone.utc).isoformat()
  try:
   with request.urlopen(request.Request(url,headers={'User-Agent':'RankAudit/2.0'}),timeout=16) as r: raw=r.read()
   data=json.loads(raw);papers=data['results'] if oa else data['message']['items']
   out=[]
   for j,row in enumerate(papers):
    if oa:
     t=row.get('title','') or '';d=(row.get('doi') or '').strip().lower().removeprefix('https://doi.org/')
     year=row.get('publication_year');author=(row.get('authorships') or [{}])[0].get('author',{}).get('display_name','') or ''
     index=row.get('id','')
    else:
     d=(row.get('DOI') or '').strip().lower();t=(row.get('title') or [''])[0]
     year=row.get('published',{}).get('date-parts',[[None]])[0][0]
     author=(row.get('author') or [{}])[0].get('family','');index=''
    t=' '.join(re.sub('<.*?>','',t).split())
    out.append([n+1,db,j+1,d,t,year,author,index])
   log.append([n+1,db,i+1,dt,q,url,'ok',len(out),hashlib.sha256(raw).hexdigest()])
   return log,out
  except Exception as e:
   log.append([n+1,db,i+1,dt,q,url,type(e).__name__+' '+str(getattr(e,'code','')),0,''])
   time.sleep(1+i)
 return log,[]
def clean(t):
 return ''.join(c for c in unicodedata.normalize('NFKD',t).casefold() if c.isalnum())
def write(dest,name,head,values):
 with (dest/name).open('x',encoding='utf8',newline='') as h:
  d=csv.writer(h);d.writerow(head.split());d.writerows(values)
def run(dest):
 dest.mkdir(exist_ok=True,parents=True)
 if any((dest/f).exists() for f in ['queries.csv','hits.csv','works.csv']):raise ValueError('use new destination')
 log=[];allpapers=[]
 def getdb(db):
  ans=[]
  for i in range(len(TERMS)):
   r=lookup(i,db);ans.append(r);print(db,i+1,len(r[1]),flush=True);time.sleep(.4)
  return ans
 with ThreadPoolExecutor(2) as ex:
  for block in ex.map(getdb,['Crossref','OpenAlex']):
   for l,x in block:log+=l;allpapers+=x
 write(dest,'queries.csv','topic source attempt utc query url status hits response_sha256',log)
 unique={};uids={};hits=[]
 for n,db,j,d,t,y,a,index in allpapers:
  name=clean(t);author=clean(''.join(a.split()[-1:]))
  key='doi:'+d if d else ('meta:'+name+'|'+author+'|'+str(y) if name else 'id:'+index)
  uid=unique.setdefault(key,len(unique)+1)
  if uid not in uids:uids[uid]=[uid,d,y,t,a,index,key.split(':')[0]]
  hits.append([n,db,j,uid,d,t,y,a,index])
 write(dest,'hits.csv','topic source position work doi title year first_author openalex',hits)
 write(dest,'works.csv','work doi year title first_author openalex key_type',uids.values())
 print(len(log),len(hits),len(uids),sum(bool(row[1]) for row in uids.values()))
if __name__=='__main__':run(Path(sys.argv[1]))
