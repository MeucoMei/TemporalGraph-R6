"""P14 public literature retrieval. Python 3.10+, pass an UNUSED output directory."""
import csv,hashlib,json,re,time,unicodedata,sys
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib import request,parse

TERMS = ['predicting response unanswered questions community question answering answer competition question age', 'answerer question recommendation temporal answer routing response propensity previous answers', 'unanswered online discussion thread predict replies first response post reply forum popularity', 'predicting who responds to whom reply recipient online discussions conversation structure timing', 'root preferential attachment thread branching discussion tree novelty ageing root bias', 'modelling structure threaded discussions reply probability online news conversation trees', 'question routing multiple answerers competition answer count propensity stack overflow', 'prediction next reply predicting user response structural and temporal online social networks', 'microscopic dynamics prediction online discussion forums conversation participant reentry prediction', 'predicting thread re entry recommender forum last reply attention interaction', 'reply behavior attention email overload who replies to whom response times', 'conversation disentanglement reply structure prediction link parent post email threads', 'link prediction predicting learner interaction social learning networks dyad forum structure', 'dynamic relational events model participation shifts directed conversational interaction email communication', 'temporal hypergraphs higher order interactions predicting first links common group affiliations', 'directed tie formation shared focus opportunity contact online communities relation event risk sets', 'selective exposure dynamic attention competition response hazard online posts discussion depth', 'survival analysis unanswered questions time first answer selection bias heterogeneity frailty', 'prediction positive reply incentive previous replies competition questions online Q&A', 'newcomer response first message replying online community commitment behavior', 'predicting message response in email mailing lists reply competition age activity', 'relational event model sampled risk set negative sampling nested case control network', 'temporal link prediction evaluation negative sampling temporal leakage candidate set graph', 'predicting link formation competing risk relational event network receiver choice recency', 'bootstrap crossed random effects pigeonhole multiple clustering users time', 'dyadic dependent observations cluster inference network data common actors']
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
