"""Public bibliographic search. Store metadata only. Python 3.10+"""
import csv,json,urllib.request as U,urllib.parse as E,time,datetime,re
from pathlib import Path
terms=['link prediction social vector clocks first communication directed reciprocity',
'temporal link prediction negative sampling evaluation candidate list shortcut',
'candidate set sampling evaluating top N recommendation rank bias',
'Simpson paradox offline evaluation recommendation propensity stratification',
'ranking stability changes linear scoring functions weights ranking regions',
'feature attribution explanations learning to rank Shapley',
'Kitagawa decomposition differences rates standardization composition',
'context aware listwise reranking recommendation SetRank',
'reciprocal rank evaluation sampling hypergeometric recommendation',
'distributionally robust ranking evaluation group shifts robustness recommender systems']
def fetch(db,q):
 url=('https://api.openalex.org/works?'+E.urlencode({'search':q,'per_page':20,'select':'title,doi,publication_year,authorships,id'}) if db=='OA' else 'https://api.crossref.org/works?'+E.urlencode({'query.bibliographic':q,'rows':20,'select':'title,DOI,author,published'}))
 r=json.load(U.urlopen(U.Request(url,headers={'User-Agent':'BibliographicReview/1.0'}),timeout=14))
 if db=='OA':
  for x in r['results']:yield (x['title'] or '',x['doi'] or '',x['publication_year'],(x['authorships'] or [{'author':{}}])[0]['author'].get('display_name',''))
 else:
  for x in r['message']['items']:yield ((x.get('title') or [''])[0],x.get('DOI',''),x.get('published',{}).get('date-parts',[['']])[0][0],(x.get('author') or [{}])[0].get('family',''))
if __name__=='__main__':
 seen={};lines=[];log=[]
 for n,q in enumerate(terms):
  for db in ['OA','CR']:
   t=datetime.datetime.now(datetime.timezone.utc).isoformat();rows=[]
   try:rows=list(fetch(db,q));state='ok'
   except Exception as e:state=type(e).__name__+' '+str(getattr(e,'code',''))
   log.append([n+1,q,db,t,state,len(rows)])
   for j,(title,d,y,first) in enumerate(rows):
    d=d.lower().replace('https://doi.org/','')
    fk=re.sub('[^a-z0-9]','',title.lower())+''.join(first.lower().split()[-1:])
    uid=seen.get(d) or seen.get(fk) or len(lines)+1
    if d:seen[d]=uid
    if fk:seen[fk]=uid
    lines.append([n+1,db,j+1,uid,d,title.replace('\n',' ')[:280],y,first[:80]])
   print(n,db,len(rows),state,flush=True);time.sleep(.6)
 for name,values,keys in [('retrieval',log,'id terms db utc status hits'),('records',lines,'id db rank cluster doi title year first')]:
  with open(name+'.csv','x',newline='',encoding='utf8') as f:
   w=csv.writer(f);w.writerow(keys.split());w.writerows(values)
