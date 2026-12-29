"""Exact normalized DOI deduplication and title metadata fallback."""
from pathlib import Path
import sys,csv
from retrieve import write,clean
def read(f):
 with f.open(encoding='utf8') as h:return list(csv.DictReader(h))
def run(dest):
 keys={};work=[];index=[];hits=0
 for label,root in [('rank',dest),('poly',dest/'poly')]:
  w,q,h=[read(root/(k+'.csv')) for k in ['works','queries','hits']]
  print(label,len(w),len(q),len(h),len(set(r['doi'] for r in w if r['doi'])))
  assert len(h)==sum(int(x['hits']) for x in q) and len(w)==len(set(r['work'] for r in h))
  hits+=len(h)
  for r in w:
   d=r['doi'];name=clean(r['title']);author=clean(''.join(r['first_author'].split()[-1:]))
   key='doi:'+d if d else ('meta:'+name+'|'+author+'|'+r['year'] if name else 'id:'+r['openalex'])
   if key not in keys:
    keys[key]=len(keys)+1;work.append([keys[key],d,r['year'],r['title'],r['first_author'],r['openalex'],r['key_type']])
   index.append([label,r['work'],keys[key]])
 print('matches',hits,'dedup',len(work),'unique DOIs',sum(bool(x[1]) for x in work))
 write(dest,'crosswalk.csv','series work record',index)
 write(dest,'merged.csv','record doi year title first_author openalex key_type',work)
if __name__=='__main__':run(Path(sys.argv[1]))
