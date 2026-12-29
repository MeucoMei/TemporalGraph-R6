"""All three retrieval batches. Use after merge.py. Same DOI-first key, no prior result modified."""
from pathlib import Path
import sys
from merge import read,clean,write
def run(dest):
 keys={};work=[];index=[];hits=0
 for label,root in [('rank',dest),('poly',dest/'poly'),('prefix',dest/'prefix')]:
  w,q,h=[read(root/(k+'.csv')) for k in ['works','queries','hits']]
  assert all(r['status']=='ok' for r in q)
  assert len(h)==sum(int(x['hits']) for x in q) and len(w)==len(set(r['work'] for r in h))
  hits+=len(h)
  for r in w:
   d=r['doi'];name=clean(r['title']);author=clean(''.join(r['first_author'].split()[-1:]))
   key='doi:'+d if d else ('meta:'+name+'|'+author+'|'+r['year'] if name else 'id:'+r['openalex'])
   if key not in keys:
    keys[key]=len(keys)+1;work.append([keys[key],d,r['year'],r['title'],r['first_author'],r['openalex'],r['key_type']])
   index.append([label,r['work'],keys[key]])
 print('all matches',hits,'dedup',len(work),'unique DOIs',sum(bool(x[1]) for x in work))
 write(dest,'all_crosswalk.csv','series work record',index)
 write(dest,'all_records.csv','record doi year title first_author openalex key_type',work)
if __name__=='__main__':run(Path(sys.argv[1]))
