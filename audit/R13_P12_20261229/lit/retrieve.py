"""P12 public literature retrieval. Python 3.10+, pass an UNUSED output directory."""
import csv,hashlib,json,re,time,unicodedata,sys
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from urllib import request,parse

TERMS = ['first time social tie formation text predicting first interactions temporal graphs information needs', 'temporal graph learning dynamic link prediction with text online social networks unseen links', 'topic similarity social link prediction homophily user interests over time social networks', 'information seeking question answering routing temporal interests expertise availability users', 'temporal question routing community question answering personalized expertise topics interest drift', 'predicting new ties co participation discussion threads online communities common exposure friendship', 'predicting user interaction social media text topic preference communication contacts common exposure', 'relational event model social networks text topics interaction dyadic conversations link formation exposure', 'network text coevolution links content information needs social ties dynamic topic models', 'temporal text attributed graph dynamic link prediction benchmark causality feature leakage', 'recommendation offline evaluation time leakage edits future features data leakage temporal recommender systems', 'stack exchange expert finding information needs tag similarity question routing temporal model', 'predicting replies online discussions thread interaction network link prediction user text content', 'new edge first interactions link prediction structural semantic similarity graph network', 'online social networks exposure versus choice homophily tie formation observational causal identification', 'information diffusion social ties activity propensity confounding matched interest similarity', 'shared exposure clicked impressions social network interaction prediction online discussion forums', 'information seeking behavior lexical convergence language coordination social connections temporal communities', 'expertise complementarity future links social question answering networks graph topic recommendation', 'negative sampling recommender evaluation exposure popularity bias candidate sampled ranking metrics', 'question asking intent prediction community question answering information seeking classification', 'temporal semantic similarity link prediction text attributed networks prior interactions using embeddings', 'co participation online forums preferential attachment triadic closure user homophily network formation', 'coexposure temporal social interaction communication link formation mailing list shared context', 'temporal link prediction emerging interests event models content control structural proximity', 'email recipient prediction temporal social networks content topic model user interest prediction', 'homophily confounding latent social network influence shared external events information', 'information processing management question routing expert recommendation question semantics times topic', 'social recommender exposure logs impressions link prediction social media user interests exposure opportunities', 'recommender systems sequential counterfactual exposure implicit feedback observational nonidentifiability']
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
