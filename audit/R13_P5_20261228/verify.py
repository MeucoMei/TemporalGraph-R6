"""Aggregate checks only. Run Python 3.10+ without -O. Restricted data are not read."""
import csv,itertools as it, math,json,hashlib
from pathlib import Path
assert __debug__
root=Path(__file__).resolve().parent
def H(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(n):return list(csv.DictReader((root/'tables'/(n+'.csv')).open(newline='',encoding='utf8')))
def eq(a,b):assert abs(float(a)-float(b))<1e-10,(a,b)
def match(rows,**kw):return [x for x in rows if all(x[k]==v for k,v in kw.items())]
def one(rows,**kw):
 r,=match(rows,**kw);return r
def dot(p,z):return sum(x*y for x,y in zip(p,z))
def vec(r,p):return [float(r[p+g]) for g in ['00','01','10','11']]
def sign(z):return int(z>1e-12)-int(z< -1e-12)
pairs=rows('pairs');metrics=rows('metrics');mix=rows('balance');effects=rows('mechanism')
decomp=rows('decomposition');transport=rows('transport')
sites=['sx-askubuntu','sx-superuser','bitcoin-alpha','email-dnc']
assert len(metrics)==200 and len(pairs)==1168 and len(effects)==224 and len(decomp)==584
for site,stage in it.product(sites,['early','late']):
 base=dict(site=site,fit=stage)
 for p in ['U','M']:
    kw=dict(**base,pool=p);g=match(mix,pool=p,reference='actual')
    ref=one(mix,site=site,pool=p,reference='main')
    q=vec(ref,'p');n=vec(ref,'n');raw=vec(one(g,site=site),'p')
    for j in range(4):eq(q[j],sum(vec(f,'p')[j] for f in g)/4)
    eq(ref['ess'],1/sum(a*a/b for a,b in zip(q,n)))
    eq(ref['max_weight'],max(a/b for a,b in zip(q,raw)))
    scores={r['method']:r for r in match(metrics,**kw)}
    for v in scores.values():
        vals=vec(v,'cell')
        for k,prob in [('raw',raw),('standard',q),('equal',[.25]*4)]:eq(dot(vals,prob),v[k])
    for r in match(pairs,**kw):
        a,b=scores[r['left']],scores[r['right']]
        for k in ('raw','standard','equal'):eq(float(a[k])-float(b[k]),r[k])
        eq(sign(float(r['raw']))*sign(float(r['standard']))==-1,r['flip'])
        eq(sign(float(r['raw']))*sign(float(r['equal']))==-1,r['equal_flip'])
        d=[a-b for a,b in zip(vec(a,'cell'),vec(b,'cell'))]
        vert=[dot(vec(t,'p'),d) for t in g]
        eq(min(vert),r['hull_min']);eq(max(vert),r['hull_max'])
        x=float(r['raw']);fractions=[x/(x-y) for y in vert if sign(x)*sign(y)==-1]
        if fractions:eq(min(fractions),r['minimum_mix'])
        else:assert not r['minimum_mix']
    for c,prefix in [('J',''),('K','H_')]:
        for r in match(effects,change=c,**kw):
            u=lambda k:float(r[k])
            eq(u('first')+u('final'),2*u('explicit'))
            eq(u('final')-u('first'),u('interaction'))
            eq(u('explicit')+u('refit')+u('residue'),u('total'))
            eq(u('width'),u('highest')-u('lowest'))
            assert u('lowest')-1e-10<=u('final')<=u('highest')+1e-10 and 0<=u('swap')<=u('width')+1e-10
            if r['group']=='all':eq(float(scores[prefix+'DRV']['raw'])-float(scores[prefix+'DR']['raw']),r['total'])
            if r['group'] in ['00','01','10','11']:
                k='cell'+r['group'];eq(float(scores[prefix+'DRV'][k])-float(scores[prefix+'DR'][k]),r['total'])
    if p=='U':before=scores;prior=raw
    else:
        for r in match(decomp,**base):
            a,b=r['left'],r['right']
            def gap(s):return [x-y for x,y in zip(vec(s[a],'cell'),vec(s[b],'cell'))]
            d0,d1=gap(before),gap(scores)
            eq(r['M_minus_U'],dot(raw,d1)-dot(prior,d0))
            eq(r['composition'],sum((q-p)*(x+y)/2 for p,q,x,y in zip(prior,raw,d0,d1)))
            eq(r['within'],float(r['M_minus_U'])-float(r['composition']))
for r in rows('simultaneous'):
 eq(r['point'],one(effects,site=r['site'],change=r['change'],fit='early',group='all',pool='M')[r['term']])
 for k,s in [('lower',-1),('upper',1)]:eq(r[k],float(r['point'])+s*float(r['critical'])*float(r['sd']))
for r in rows('same'):
 eq(r['total'],float(r['same_contribution'])+float(r['switch_contribution']))
 if r['site']!='email-dnc':
    a=match(rows('transitions'),**{k:r[k] for k in ['site','fit','contrast']})
    eq(sum(float(x['contribution']) for x in a),r['total'])
for r in transport:
 eq(r['test'],one(effects,group='all',fit='early',site=r['site'],pool=r['pool'],change=r['change'])['total'])
 for k in ('carry','adjusted'):eq(abs(float(r[k])-float(r['test'])),r[k+'_error'])
 eq(float(r['carry_error'])>float(r['adjusted_error']),r['better'])
if (root/'log').exists():
 stat=json.loads((root/'tables/stats.json').read_text())
 for k,v in stat['outputs'].items():
    if k!='transitions.csv':assert v==H(root/'tables'/k)
 for stage in ['a1','b1']:
    for l in (root/'log'/(stage+'.source')).read_text().splitlines():
        v,k=l.split();assert H(root/Path(k).name)==v
 assert sum(json.loads(p.read_text())['parity_values'] for p in (root/'log').glob('a1*.json'))==4030400
 for site in sites:
    u=json.loads((root/'log'/('a1-'+site+'.json')).read_text())
    assert u['output']==stat['inputs'][site] and u['protocol']==H(root/'protocol.md') and u['runtime']['gpu_devices']==0
if (root/'SHA256SUMS.txt').exists():
 for l in (root/'SHA256SUMS.txt').read_text().splitlines():
    h,k=l.split('  ',1);assert H(root/k)==h,k
for fit,p in it.product(['early','late'],'UM'):
 a=match(pairs,fit=fit,pool=p)
 print(fit,p,len(a),sum(int(r['flip']) for r in a),sum(int(r['equal_flip']) for r in a))
print('PASS. Aggregate arithmetic. Replaying private perturbations and draws needs the original records.')
