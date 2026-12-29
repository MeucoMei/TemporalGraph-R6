"""Documentary admission, recorded separately from the narrower conditional study."""
from pathlib import Path as P
import tarfile,csv,hashlib,datetime as dt,json,re
R=P('rel');Q=P('private')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(f,x):
 with (R/f).open('x',encoding='utf8',newline='\n') as h:h.write(json.dumps(x,indent=1,ensure_ascii=False)+'\n')
def main():
 docs={k['key']:k for f in ['catalog.json','additional.json'] for k in json.loads((R/f).read_bytes())}
 for k,v in docs.items():
  if v.get('sha256'):assert sha(Q/k)==v['sha256']
 headers={};N=0;vid=set();authors=set();timestamps=[];n_rand=0
 with tarfile.open(Q/'krfile','r:gz') as f:
  for x in f:
   if not x.name.endswith('.csv') or x.size<250:continue
   h=f.extractfile(x);cols=h.readline().decode().strip().split(',')
   headers[P(x.name).name]=cols
   if '/log_' in x.name:
    assert set(['time_ms','user_id','video_id','is_follow','is_rand'])<=set(cols)
    nn=0
    for row in h:
     a=row.split(b',');assert len(a)==len(cols)
     # No outcome columns consulted for screening.
     nn+=1;vid.add(a[1]);n_rand+=int(a[17])
    N+=nn
   if 'features_basic' in x.name:
    assert cols[:2]==['video_id','author_id']
    for row in h:authors.add(row.split(b',')[0])
 assert not vid-authors
 rf=(Q/'rf').read_text(encoding='utf8').replace('\\','')
 schema=' '.join(re.sub('<[^>]*>',' ',(Q/'m3schema').read_text(encoding='utf8')).split())
 signals={'m3':[k for k in ['is_follow_enter','is_follow_leave','follow_author_cnt','cancel_follow_author_cnt','show_timestamp','without entering','live_play_start_timestamp','live_play_end_timestamp'] if k in schema],
 'rf':[k for k in ['request_timestamp','request_id','realshow','author_id','user_id','follow'] if k in rf]}
 assert len(signals['m3'])==8 and len(signals['rf'])==6
 assert 'is_follow_enter' not in rf and 'follow_timestamp' not in rf
 assert all('is_follow_enter' not in z and 'follow_timestamp' not in z for z in headers.values())
 inventory=json.loads((Q/'m3').read_bytes())
 for z in json.loads((R/'m3.json').read_bytes())['files']:
  src=next(v for v in inventory if v['path']==z['path'])
  assert src['lfs']['oid']==z['sha256'] and src['size']==z['size']
 verdict=list(csv.DictReader((R/'sources.csv').open(encoding='utf8')))
 for row in verdict:
  ok=all(row[k]=='yes' for k in ['available','opportunity','display','prior_both','transition','past_controls'])
  assert not ok
 dump('gate.json',dict(time=dt.datetime.now(dt.timezone.utc).isoformat(),source={p:sha(R/p) for p in ['protocol.md','supplement.md','m3.json','catalog.json','additional.json','sources.csv','gate.py']},kuairand=dict(archive_sha256=sha(Q/'krfile'),headers=headers,log_rows=N,random=n_rand,distinct_logged_videos=len(vid),without_basic=len(vid-authors)),evidence=signals,rows=len(verdict),eligible=0,status='DATA_BLOCKED',criterion='Documented affirmative support on every axis in one accessible source. Unknown is not an affirmative.',note='Manual review and programmatic field checks. No performance comparison across sources.'))
 print('DATA_BLOCKED',len(verdict),N,n_rand,len(vid),len(vid-authors))
if __name__=='__main__':main()
