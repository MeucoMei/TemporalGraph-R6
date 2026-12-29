"""Independent targeted retry for any topics absent in both databases."""
from retrieve import csv,Path,sys,write,time,lookup,TERMS,clean
def read(f):
 with f.open(encoding='utf8') as r:return list(csv.DictReader(r))
def main(dest):
 q=read(dest/'queries.csv');seen={int(r['topic']) for r in q if r['status']=='ok'}
 logs=[];extra=[];papers=read(dest/'works.csv')
 def k(d,t,a,y,idx):
  return 'doi:'+d if d else ('meta:'+clean(t)+'|'+clean(''.join(a.split()[-1:]))+'|'+str(y) if t else 'id:'+idx)
 keys={k(r['doi'],r['title'],r['first_author'],r['year'],r['openalex']):int(r['work']) for r in papers}
 for n in sorted(set(range(1,len(TERMS)+1))-seen):
  log,rows=lookup(n-1,'Crossref')
  logs+=log
  print(n,len(rows),flush=True)
  for topic,db,j,d,t,y,a,i in rows:
   key=k(d,t,a,y,i)
   if key not in keys:
    keys[key]=len(keys)+1
    papers.append(dict(work=keys[key],doi=d,year=y,title=t,first_author=a,openalex=i,key_type=key.split(':')[0]))
   extra.append([n,db,j,keys[key],d,t,y,a,i])
  time.sleep(1)
 write(dest,'supplement_queries.csv','topic source attempt utc query url status hits response_sha256',logs)
 write(dest,'supplement_hits.csv','topic source position work doi title year first_author openalex',extra)
 write(dest,'combined.csv','work doi year title first_author openalex key_type',[r.values() for r in papers])
 print('combined',len(papers),len(set(r['doi'] for r in papers if r['doi'])))
if __name__=='__main__':main(Path(sys.argv[1]))
