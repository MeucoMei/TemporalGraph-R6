"""Merge two searches, preserving the mapping from hits to tentative records."""
import sys, csv
from pathlib import Path
from retrieve import clean,write
def run(dest):
 out,table,logs={},[],{}
 def read(path):
  with path.open(encoding='utf8') as r:return list(csv.DictReader(r))
 for label,path in [('initial',dest),('randomized',dest/'randomized')]:
  hits=read(path/'hits.csv');q=read(path/'queries.csv');records=read(path/'works.csv')
  print(label,len(hits),len(q),sum(r['status']=='ok' for r in q),len(records))
  assert len(hits)==sum(int(x['hits']) for x in q)
  for x in records:
   doi=x['doi'];t=clean(x['title'])
   title=t+'|'+clean(''.join(x['first_author'].split()[-1:]))
   key=(logs.get(doi) if doi else None) or (logs.get(title) if t else None) or len(out)+1
   if doi:logs[doi]=key
   if t:logs[title]=key
   if key not in out:out[key]=[key,doi,x['year'],x['title'],x['first_author']]
   table.append([label,x['work'],key])
 print('Total distinct tentative works',len(out))
 write(dest,'merged.csv','record doi year title first_author',out.values())
 write(dest,'crosswalk.csv','round work record',table)
if __name__=='__main__':run(Path(sys.argv[1]))
