"""Public-only standard-library integrity and aggregate check."""
from pathlib import Path
import json,hashlib,csv,math
R=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256((R/p).read_bytes()).hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def rows(p):
 with (R/p).open(encoding='utf8') as f:return list(csv.DictReader(f))
manifest=(R/'SHA256SUMS.txt').read_text(encoding='utf8').splitlines()
for line in manifest:
 h,k=line.split('  ',1);assert sha(k)==h,k
for n in ['shows','sessions','tests','rows_train','fits','rows_test','evaluation','gate','stats','lock']:
 d=read(n+'.json')
 for k,h in (d['binding']['files'] if n=='lock' else d.get('code',d.get('source',{}))).items():assert sha(k)==h,k
z=read('stats.json');q=read('recheck.json')
for k,h in read('replicate.json')['source'].items():assert sha(k)==h
assert read('replicate.json')['status']=='PASS' and read('replicate.json')['maximum_error']<1e-9
assert sha('ranges.jsonl')==read('transfer.json')['range_log_sha256']
assert z['lock']==read('evaluation.json')['lock']==sha('lock.json')
assert q['stats']==sha('stats.json') and q['status']=='PASS'
assert read('fits.json')['end']<read('lock.json')['time']<read('evaluation.json')['start']<read('evaluation.json')['end']<z['start']
assert read('gate.json')['eligible']==0 and z['strict']=='DATA_BLOCKED'
assert len(read('fits.json')['files'])==5 and len(rows('sources.csv'))==9
assert len(read('rows_train.json')['days'])==14 and len(read('rows_test.json')['days'])==7
m={r['model']:r for r in rows('metrics.csv')};assert set(m)==set(['C','CO','CV','F','S'])
assert int(m['F']['n'])==sum(read('rows_test.json')['days'])==z['rows']
g=rows('groups.csv')
for i in ['n','positive']:
 assert sum(int(x[i]) for x in g[:4])==sum(int(x[i]) for x in g[5:])==int(m['F'][i])
t=sorted(rows('tests.csv'),key=lambda r:float(r['p']))
assert len(t)==8 and len(set((v['metric'],v['control']) for v in t))==8
for i,x in enumerate(t):
 k=x['metric'];d=float(m[x['control']][k])-float(m['F'][k])
 p=min(1,max((8-j)*float(a['p']) for j,a in enumerate(t[:i+1])))
 s=float(x['sd'])*z['critical']
 for col,v in [('gain',d),('sim_lower',d-s),('sim_upper',d+s),('p_holm',p)]:assert abs(float(x[col])-v)<1e-10
 assert int(x['passed'])==int(p<.05 and float(x['sim_lower'])>0 and s>0)
assert sum(int(x['passed']) for x in t)==z['passed']
assert (z['passed']==8)==(z['supplement']=='CONSISTENT_INCREMENT')
assert len(set(r['doi'] for name in ['hits','recovered','final26'] for r in rows('lit/'+name+'.csv')))==822
print('PASS',len(manifest),'hashes, two distinct gates, five fits, eight aggregate tests, 822 DOI records')
