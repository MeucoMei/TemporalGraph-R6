"""Independently verify selected DOI titles using single-work Crossref endpoint."""
from pathlib import Path
from retrieve import write,clean,datetime,timezone,csv,json,hashlib,request,time
from concurrent.futures import ThreadPoolExecutor
import sys
DOIS=[
 "10.1145/1147954.1147956",
 "10.1145/3219819.3220088",
 "10.1145/3447548.3467349",
 "10.1145/3488560.3498490",
 "10.1007/s10994-024-06679-9",
 "10.1145/3600211.3604671",
 "10.1016/j.eswa.2023.121164",
 "10.1088/2632-072X/ac52e6",
 "10.1145/3626772.3657794",
 "10.1145/3539597.3570469",
 "10.1038/s41586-021-03788-6",
 "10.1145/3627673.3679531",
 "10.1214/09-EJS526",
 "10.1016/j.ipm.2021.102707"
]
def verify(doi):
 url='https://api.crossref.org/works/'+doi
 out=[]
 for a in range(2):
  utc=datetime.now(timezone.utc).isoformat()
  try:
   with request.urlopen(request.Request(url,headers={'User-Agent':'RankAudit/2.0'}),timeout=10) as r:raw=r.read()
   s=json.loads(raw)['message'];title=s['title'][0]
   assert doi.lower()==s['DOI'].lower()
   rec=records.get(doi.lower(),{})
   if rec:status='title_match' if clean(rec['title'])==clean(title) else 'title_difference'
   else:status='web_addition'
   out.append([utc,doi,url,a+1,status,rec.get('work',''),title,s['published']['date-parts'][0][0],hashlib.sha256(raw).hexdigest()])
   time.sleep(.5);break
  except Exception as e:
   out.append([utc,doi,url,a+1,type(e).__name__+' '+str(getattr(e,'code','')),'','','',''])
   time.sleep(1)
 return out
if __name__=='__main__':
 dest=Path(sys.argv[1])
 with (dest/'works.csv').open(encoding='utf8') as h:records={r['doi']:r for r in csv.DictReader(h)}
 with ThreadPoolExecutor(2) as ex:result=[x for y in ex.map(verify,DOIS) for x in y]
 write(dest,'checked.csv','utc doi url attempt status work title year response_sha256',result)
 for row in result:print(row[1],row[4])
