"""Independently verify selected DOI titles using single-work Crossref endpoint."""
from pathlib import Path
from retrieve import write,clean,datetime,timezone,csv,json,hashlib,request,time
from concurrent.futures import ThreadPoolExecutor
import sys
DOIS='10.1145/3018661.3018733 10.1126/science.abl4476 10.1145/3511808.3557624 10.1145/3604915.3608777 10.1145/1772690.1772793 10.1371/journal.pone.0098914 10.1109/sitis.2015.52 10.1145/3534678.3539192 10.1093/ije/dyac067 10.1145/3018661.3018699 10.1177/0049124111404820 10.1016/j.ipm.2019.02.017 10.1007/s10994-023-06475-x 10.1140/epjds12 10.2139/ssrn.1115748'.split()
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
