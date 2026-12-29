"""Check the exact P11 public package with the Python standard library, normal mode."""
import csv,hashlib,json,math
from pathlib import Path
r=Path(__file__).parent
assert __debug__
def sha(f):
    p=r/f
    assert p.is_file() and not p.is_symlink() and r.resolve() in p.resolve().parents
    return hashlib.sha256(p.read_bytes()).hexdigest()
def read(f):return json.loads((r/f).read_bytes())
def rows(f):return list(csv.DictReader((r/f).open(encoding='utf8',newline='')))
def check(d):
    for k,h in d.items():assert sha(k)==h,k
def eq(a,b):assert abs(float(a)-b)<1e-11,(a,b)
mf='SHA256SUMS.txt'
lines=(r/mf).read_text(encoding='utf8').splitlines()
files={k:h for h,k in [s.split('  ',1) for s in lines]}
assert len(lines)==len(files) and set(files)=={p.relative_to(r).as_posix() for p in r.rglob('*') if p.is_file() and p.name!=mf and '__pycache__' not in p.parts}
check(files)
L=read('lock.json');G=read('gate.json');S=read('stats.json');D=read('diagnostic.json');R=read('recheck.json')
assert sha('lock.json')==G['lock']==D['locked']=='bd39c3e9295f4ce974807e79bc18120c3a290e8cd54fc8bd9dd5a18eed923d3c'
assert L['binding']['registration']=='4e364bd31db6bc70865aaee0396f7a7b5ba8fd79'
check(L['binding']['public']);check(G['hashes']);check(S['files'])
assert sha('gate.json')==S['gate'] and sha('stats.json')==R['stats']
assert G['status']==R['status']==D['status']=='PASS' and R['max_abs_error']<=R['tolerance']
assert D['script']==sha('diagnose.py') and R['program']==sha('check.py')
assert len(L['binding']['private'])==24 and S['draws']==5000
sites=list(read('inputs.json'))
M={(x['site'],x['model']):x for x in rows('metrics.csv')}
B=rows('balance.csv');A=rows('contrasts.csv');W=rows('windows.csv')
assert (len(M),len(B),len(A),len(W))==(24,78,60,72)
valid=[];veto=[];tot=0
for s in sites:
    x=S['sites'][s];t=read(s+'_score.json');f=read(s+'_fit.json');u=D['sites'][s]
    assert f['end']<L['time']<t['start']<t['end']<G['time']<S['start']
    assert f['stream']['sample_hash']==t['stream']['fit_sample']
    for k,h in f['models'].items():assert L['binding']['private'][k]==h
    assert x['n']==t['stream']['retained']==u['case_sets'] and u['term_rows']==x['n']*20 and u['matched']==x['matches']
    assert u['fit_and_score_digests'] and x['n']==x['eligible']
    tot+=x['n']
    bal=[q for q in B if q['site']==s];assert len(bal)==13
    for q in bal:
        sd=float(q['sd'])
        eq(q['smd'],(float(q['case'])-float(q['control']))/sd if sd else 0.)
    eq(x['max_smd'],max(abs(float(q['smd'])) for q in bal))
    for k in 'ECTS':
        a=M[s,k];assert int(a['n'])==x['n'] and float(a['logp'])<0
        assert 0<=float(a['hit1'])<=float(a['hit3'])<=float(a['hit10'])<=1
    z=[q for q in A if q['site']==s and q['family']=='primary']
    assert [(q['left'],q['right'],q['metric']) for q in z]==[('T','C','logp'),('T','S','logp'),('T','C','mrr'),('matched','control','signal')]
    if any(float(z[i]['upper'])<0 for i in (0,2)):veto.append(s)
    if all(int(q['passed']) for q in z) and min(float(z[i]['estimate']) for i in (0,2))>=.005 and x['matches']>=200 and x['sources_matched']>=100 and x['max_smd']<=.10:valid.append(s)
    vw=read('window_check.json')
    assert vw['script']==sha('inspect_windows.py') and vw['status']=='PASS' and vw['table']==sha('windows.csv')
    for q in W:
        if q['site']!=s:continue
        if q['term']=='placebo':
            assert all(q[k]==v for k,v in vw['exact'][s].items())
        else:eq(q['difference'],float(q['positive'])-float(q['other']))
for fam,n in [('primary',24),('secondary',36)]:
    part=sorted((z for z in A if z['family']==fam),key=lambda z:float(z['p']))
    assert len(part)==n;adj=0
    for j,z in enumerate(part):
        s=z['site'];k=z['metric'];val=float(z['estimate'])
        if k!='signal':eq(val,float(M[s,z['left']][k])-float(M[s,z['right']][k]))
        adj=min(1.,max(adj,(n-j)*float(z['p'])));eq(z['p_holm'],adj)
        delta=float(z['sd'])*S['summary'][fam]['critical']
        eq(z['lower'],val-delta);eq(z['upper'],val+delta)
        assert int(z['passed'])==int(delta>0 and val>delta and adj<.05)
    assert sum(int(z['passed']) for z in part)==S['summary'][fam]['passed']
assert not valid and not veto and S['decision']['statistical_gate'] is False
assert sum(q['m_ge2'] for q in S['sites'].values())==24211
assert len(rows('lit/works.csv'))==649 and len(rows('lit/hits.csv'))==800
assert len([q for q in rows('lit/checked.csv') if q['title']])==15
print('PASS',len(lines),'hashes,',tot,'cases, 60 contrasts, mechanism not admitted')
