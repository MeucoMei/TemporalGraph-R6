"""P10 public literature retrieval. Python 3.10+, pass an UNUSED output directory."""
import csv,hashlib,json,re,time,unicodedata,sys
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib import request,parse

TERMS = ["per query gain prediction selective reranking information retrieval","differential query performance prediction ranking effectiveness difference query expansion","query performance prediction ranking gains risk sensitive query routing","selective query expansion retrieval effectiveness prediction failure","selective application of reranking query level relative gain learning","safe query expansion risk sensitive retriever ranker regret","selective retrieval personalized reranking learning query dependent ranking model selection","query performance prediction query variant selection detrimental reranking","safe learning to rank baseline risk minimization conservative policy improvement","calibration of model confidence accuracy gain classifier cascade deferral","learning to defer comparative advantage confidence correction decisions","constrained policy learning paired outcomes policy improvement high confidence","calibration risk prediction errors model selection selective inference validation","noninferiority risk control machine learning testing decision calibration","conformal risk control ranking utility candidate recall prediction set","Learn then Test calibration simultaneous risk control multiple losses","prediction powered risk control distribution shift ranking temporal calibration","selective prediction abstention validation risk threshold multiple testing","calibration selected predictions post selection bias quantile ranking model","multivalid calibration decision loss prediction ranking subgroups","direct metric optimization ranking swap loss lambda gradient reciprocal rank","predicted change metric listwise loss counterfactual evaluation reranking","utility based document reordering pairwise gain learning to rank","ranking benefit prediction query difficulty metric residual net risk","cascade ranking early exit effectiveness prediction tradeoff expected reward","retrieval candidate generation recall bottleneck recommender two stage ranker","candidate expansion recall recommendation user ranking utility constrained re-ranking","candidate generation bias reranking fairness capacity constraint multi stage","group fairness constrained top k ranking randomized ranking exposure opportunities","long tail recommendation ranking head protection novelty relevance tradeoff top k","user reciprocity reciprocal recommendation new relationships link prediction","directed reciprocity temporal link prediction new links prediction new edge candidates","temporal link prediction novel edges repeated new link inductive risk","social link recommender systems friendship candidate generation reciprocity bias","graph link prediction temporal graph benchmarking historical training negative sampling","conditional risk calibration uncertainty quantification recommender systems ranking","offline evaluation retrieval ranker covariate shift query prediction fail","risk aware personalized search selective rank fusion baselines query comparison","two stage ranking candidate retrieval fairness reranking under uncertainty","reciprocal rank guarantee prediction gains post ranking interventions personalized retrieval"]
def lookup(n,db):
 q=TERMS[n];oa=db=='OpenAlex'
 params={'search':q,'per_page':25,'select':'id,title,publication_year,doi,authorships'} if oa else {'query.bibliographic':q,'rows':25,'select':'DOI,title,published,author'}
 url=('https://api.openalex.org/works?' if oa else 'https://api.crossref.org/works?')+parse.urlencode(params)
 log=[]
 for i in range(6):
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
   if getattr(e,'code',None) in [403,429]:break
   time.sleep(.6+i/4)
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
   r=lookup(i,db);ans.append(r);print(db,i+1,len(r[1]),flush=True);time.sleep(.65)
   if db=='OpenAlex' and any('429' in t[6] or '403' in t[6] for t in r[0]):break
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
