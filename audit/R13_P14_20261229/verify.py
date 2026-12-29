"""Public aggregate checks only. For outcome-level verification use review.py privately."""
from pathlib import Path
import json,csv,hashlib,math
root=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256((root/f).read_bytes()).hexdigest()
def rd(f):return json.loads((root/f).read_bytes())
def rows(f):
 with (root/f).open(encoding='utf8') as h:return list(csv.DictReader(h))
rw=rd('reweight.json');sp=rd('splits.json')
assert rw['study']==sha('stats.json') and rw['code']==sha('reweight.py') and rw['n']==160 and rw['status']=='PASS'
assert sp['lock']==sha('lock.json') and sp['table']==sha('split_counts.csv') and sp['code']==sha('splits.py')
assert all(int(r['trees'])==50 for r in rows('split_counts.csv'))
assert len(rows('matched.csv'))==48
assert all(abs(q-rd('stats.json')['summary'][group]['critical'])<1e-9 for group,q in rw['critical'].items())
manifest=(root/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
for l in manifest:
 h,f=l.split('  ',1);assert sha(f)==h
assert sha('inputs.json')=='3cf97085dbcc76d1ea6e4a6944670425e77f569809d0961d12804747b36b504e'
assert sha('centos.json')=='1d0cf7d98ae585185c40aa950264da0532cefb3c30a6698d4fa804a86cb27cf5'
assert sha('protocol.md')=='659d20cc65445cb04facfe07738eaeecb0053c1e7a2e38e3fd6f7d1a9d3cab9a'
assert sha('supplement.md')=='3f493606570840d60fd22b5043e132d92f7bfd1120f74e8200ba5405868f2e9d'
st=rd('stats.json');lk=rd('lock.json');review=rd('review.json')
assert len(lk['binding']['models'])==24 and review['status']=='PASS'
assert sha('stats.json')==review['stats'] and sha('review.py')==review['code'] and sha('lock.json')==st['lock']
for source in [st['tables'],st['receipts'],lk['binding']['source'],rd('clock.json')['source'],rd('tests.json')['source']]:
 for f,h in source.items():assert sha(f)==h,f
assert st['original']==rd('clock.json')['status']=='BLOCKED_UNQUALIFIED_CLOCK'
assert rd('clock.json')['fb_counter']==dict(total=15423,duplicate=34,sender_drop=2,clock_drop=15387)
met={(v['site'],v['pool'],v['model']):v for v in rows('metrics.csv')}
assert len(met)==28
errs=[]
for s in ['rh','ce']:
 a=rd(s+'_fit.json');b=rd(s+'_score.json')
 assert a['end']<lk['time']<b['start']<b['end']<st['start']<st['end']<review['start']
 assert b['lock']==st['lock'] and a['tests']==sha('tests.json')
 assert len(a['models'])==12 and all(lk['binding']['models'][k]==v for k,v in a['models'].items())
 for p in ['uniform','recent']:
  q=b['sample'][p];tag=s+'_'+p
  assert q['prefix']==a['sample'][p]['prefix']
  assert q['n']/q['eligible']==q['coverage'] and q['n']==int(met[s,p,'T']['n'])
  if q['variation']<200 or q['variable_sources']<100:errs.append(tag+'_support')
  if q['coverage']<.95:errs.append(tag+'_coverage')
  parts=[x for x in rows('states.csv') if (x['site'],x['pool'])==(s,p)]
  assert sum(int(z['entries']) for z in parts)==q['n']*20 and sum(int(z['cases']) for z in parts)==q['n']
  assert len(parts)==12
for fam,n in [('primary',32),('secondary',128)]:
 f=sorted([x for x in rows('contrasts.csv') if x['family']==fam],key=lambda r:float(r['p']))
 assert len(f)==len(set(tuple(r[j] for j in ['site','pool','left','right','metric']) for r in f))==n
 critical=st['summary'][fam]['critical'];adj=0.
 for i,r in enumerate(f):
  s,p,k=r['site'],r['pool'],r['metric']
  d=float(met[s,p,r['left']][k])-float(met[s,p,r['right']][k])
  sd=float(r['sd']);adj=min(1.,max(adj,(n-i)*float(r['p'])))
  for key,v in [('p_holm',adj),('estimate',d),('lower',d-critical*sd),('upper',d+critical*sd)]:
   assert abs(float(r[key])-v)<1e-10
  yes=int(r['passed']);assert yes==int(sd>0 and adj<.05 and d>critical*sd)
  if fam=='primary':
   tag='_'.join([s,p,r['right'],k])
   if not yes:errs.append(tag+'_uncertain')
   if r['right']=='R' and d<.005:errs.append(tag+'_size')
 assert sum(int(r['passed']) for r in f)==st['summary'][fam]['passed']
assert sorted(st['reasons'])==sorted(errs)
assert st['supplement']==('NOT_ADMITTED' if errs else 'REQUIRES_FURTHER_REVIEW')
print('PASS',len(manifest),'hashes, 24 fits, 4 candidate sets, 160 contrasts, decisions',st['original'],st['supplement'])
