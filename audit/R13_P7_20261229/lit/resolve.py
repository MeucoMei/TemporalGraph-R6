"""Retain the original failed lookups; separately check DOI registry and subtitle."""
from pathlib import Path
from retrieve import write,datetime,timezone,hashlib,json,request,sys
def run(dest):
 results=[]
 for url in ['https://api.datacite.org/dois/10.4230/LIPIcs.ICALP.2018.28','https://api.crossref.org/works/10.1145/3132847.3132938']:
  utc=datetime.now(timezone.utc).isoformat()
  try:
   with request.urlopen(request.Request(url,headers={'User-Agent':'RankAudit/2.0'}),timeout=15) as r:raw=r.read()
   data=json.loads(raw)
   if 'datacite' in url:
    x=data['data']['attributes'];doi=x['doi'];title=x['titles'][0]['title']
   else:
    x=data['message'];doi=x['DOI'];title=': '.join(x['title']+x['subtitle'])
   assert url.lower().endswith(doi.lower())
   results.append([utc,url,'ok',doi,title,hashlib.sha256(raw).hexdigest()])
  except Exception as e:results.append([utc,url,type(e).__name__+' '+str(getattr(e,'code','')),'','',''])
 write(dest,'resolved.csv','utc url status doi title response_sha256',results)
 print(results)
if __name__=='__main__':run(Path(sys.argv[1]))
