"""P13 public literature retrieval. Python 3.10+, pass an UNUSED output directory."""
import csv,hashlib,json,re,time,unicodedata,sys
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib import request,parse

TERMS = ['social link formation opportunity exposure recommendation causal friendship people you may know experimental data', 'people you may know recommendation randomized experiment weak ties LinkedIn new connections', 'who to follow twitter link formation recommendations exposure social ties field experiment', 'friend recommendations social networks exposure selection new links graph growth', 'social tie formation exposure common focus meeting choice homophily', 'friendship choice opportunity social selection meeting preferences networks interaction', 'exposure recommendation network evolution follow conversion platform social capital', 'information diffusion exposure first social interaction tie formation impression timestamp', 'opportunity exposure actual communication social network link formation browsing profiles', 'link recommendation impression dataset candidate friend request online social networks', 'who to follow recommendation feedback follow through user network temporal', 'short video recommendation follow prediction creator author relationship engagement dataset', 'follow behavior predicting first time following exposure creator user interactions recommendation', 'random exposure candidate pool short video bias KuaiRand recommendation dataset', 'multi stage recommender full stage cascade datasets impression logs unexposed items candidate sets', 'Kuaishou social relationships follow recommendation causal exposure engagement', 'social network dataset edge timestamp conditional exposure impressions link prediction', 'user generated content information value usefulness information quality following intention', 'impact information quality social ties new follower conversion online communities', 'directed links social networks formation tradeoff information novelty diversity exposure', 'online dating recommendations interactions impressions profile views reciprocal matching datasets', 'opportunity communication conversion browsing dating platform messaging data randomized exposure', 'online platforms natural experiment exposure popularity follow behavior new ties', 'separating exposure relevance propensity biases recommender systems causal inference', 'causal inference interference social network link recommendation randomized experiments exposure', 'recommender bias click conversion selection missing propensity joint exposure sequential feedback', 'position bias visibility attention examination ranking clickthrough causal estimation recommendation', 'impression logs actual exposure vs viewability recommendation attention social network news recommendation', 'sequential recommendation data leakage temporal splitting recommendation conversion delayed feedback', 'temporal link prediction evaluation future leakage negative sampling first links contact', 'target trial emulation immortal time time varying exposure post treatment selection causal inference', 'social network influence homophily confounded selection online relationships longitudinal', 'newsfeed exposure social tie strength online networks randomized feed experiment', 'profile visit conversion follow behavior recommendation opportunity conditional link probability']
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
