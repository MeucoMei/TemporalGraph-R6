"""Independently verify selected DOI titles using single-work Crossref endpoint."""
from pathlib import Path
from retrieve import write,clean,datetime,timezone,csv,json,hashlib,request,time
from concurrent.futures import ThreadPoolExecutor
import sys
DOIS='10.1145/2433396.2433401 10.1007/s11280-012-0162-8 10.1109/msr.2013.6624015 10.1109/infocom.2018.8485927 10.1111/j.1467-9531.2008.00203.x 10.1111/j.1083-6101.2006.00033.x 10.1007/s41109-021-00357-8 10.1017/nws.2019.57 10.1214/07-aoas122 10.1016/j.im.2018.04.003 10.1145/3375462.3375533 10.1016/j.ipm.2017.04.002 10.1017/pan.2019.10 10.1007/s10994-023-06475-x 10.1214/12-aos1005'.split()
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
