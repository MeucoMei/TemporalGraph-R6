"""Independently verify selected DOI titles using single-work Crossref endpoint."""
from pathlib import Path
from retrieve import write,clean,datetime,timezone,csv,json,hashlib,request,time
from concurrent.futures import ThreadPoolExecutor
import sys
DOIS='10.1109/tcss.2025.3547120 10.1145/3732295 10.1109/tkde.2021.3108513 10.1016/j.socnet.2021.08.004 10.1609/icwsm.v8i1.14507 10.1007/s13278-020-0632-4 10.1017/nws.2019.57 10.1609/icwsm.v4i1.14015 10.1109/scse53661.2021.9568278 10.1017/nws.2020.20 10.1109/ijcnn.2018.8489644 10.1140/epjds/s13688-015-0062-0 10.1038/s41598-022-21168-6 10.1007/s13278-021-00787-3 10.1007/s41109-023-00597-w'.split()
def verify(doi):
 url='https://api.crossref.org/works/'+doi
 out=[]
 for a in range(14):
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
