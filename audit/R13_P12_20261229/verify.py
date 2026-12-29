"""Run in a clean copy with Python 3.10+ and no private files."""
from pathlib import Path
import csv,json,hashlib,math
R=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256((R/f).read_bytes()).hexdigest()
def get(f):return json.loads((R/f).read_bytes())
def table(f):
 with (R/f).open(encoding='utf8') as h:return list(csv.DictReader(h))
manifest=(R/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
for l in manifest:
 h,f=l.split('  ',1);assert sha(f)==h
lock=get('lock.json');st=get('stats.json')
for group in [lock['binding']['source'],st['tables'],st['receipts'],get('review.json')['source']]:
 for f,h in group.items():assert sha(f)==h
assert len(lock['binding']['models'])==14 and len(get('inputs.json'))==24
assert sha('lock.json')==st['lock'] and sha('stats.json')==get('recheck.json')['stats']
assert sha('inputs.json')=='a81e2224f45115aa417d716f8f07f1a5e9cbefe4b0823b69b0b3095bbac2f7ce'
for s in ('py','ub'):
 a=get(s+'_fit.json');b=get(s+'_score.json')
 assert a['end']<lock['time']<b['start']<b['end']<st['start']
 assert a['sample']['fit_prefix']==b['sample']['fit_prefix'] and b['lock']==sha('lock.json')
 assert all(lock['binding']['models'][k]==v for k,v in a['models'].items())
met={(r['site'],r['model']):r for r in table('metrics.csv')}
assert len(met)==14
for f,n in [('primary',24),('secondary',46)]:
 rows=sorted((r for r in table('contrasts.csv') if r['family']==f),key=lambda r:float(r['p']))
 assert len(rows)==n and len(set((r['site'],r['left'],r['right'],r['metric']) for r in rows))==n
 cum=0
 for i,r in enumerate(rows):
  a,b=[float(met[r['site'],r[x]][r['metric']]) for x in ['left','right']]
  delta=a-b;se=float(r['sd']);q=st['summary'][f]['critical']
  cum=min(1,max(cum,(n-i)*float(r['p'])))
  for k,num in [('estimate',delta),('p_holm',cum),('lower',delta-q*se),('upper',delta+q*se)]:
   assert abs(float(r[k])-num)<1e-10
  assert int(r['passed'])==int(cum<.05 and delta>q*se and se>0)
 assert sum(int(r['passed']) for r in rows)==st['summary'][f]['passed']==0
assert all(st['decision'][k]['status']=='NOT_ADMITTED' for k in 'NDX')
print('PASS',len(manifest),'hashes, 14 diagnostic fits, 70 aggregate contrasts, three stops')
