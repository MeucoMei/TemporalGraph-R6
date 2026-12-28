"""Audit received digests, tail counts and clocks. No model access."""
from verify import *
from email.utils import parsedate_to_datetime as dt
from datetime import datetime
assert __debug__
for path in (code/'ref.sha256',audit/'log/dev.sha256',audit/'log/post.sha256',audit/'log/tails.sha256'):
    for line in path.read_text().splitlines():
        h,fn=line.split(None,1)
        assert sha(code/fn)==h,fn
p=read(audit/'preflight.json')
assert p['registration']==sha(code/'registration')==sha(audit/'log/registration')
assert sha(code/'protocol.md')==(code/'registration').read_text().splitlines()[1].split()[0]
assert sha(audit/'readout_lock.json')==(code/'lock.sha256').read_text().split()[0]
phases=[dt((code/'registration').read_text().splitlines()[0])]
for stage in ['dev','score','stats','tails']:
    phases+= [dt((audit/'log'/(stage+'.'+k)).read_text()) for k in ('claim','done')]
assert phases==sorted(phases) and phases[1]<datetime.fromisoformat(read(audit/'readout_lock.json')['utc'])<phases[3]
print('Execution records ordered, internal registration and script digests checked.')
old=read(pub/'legacy.json');new=read(pub/'screen.json')
tables=rows(pub/'tails.csv')
assert len(tables)==len(old+new)==56
for a,b in zip(old+new,tables):
    assert all(a[k]==b[k] for k in ('dataset','pool','pair')) and b['family']==a.get('family','P2')
    assert int(b['le0'])+int(b['ge0'])-int(b['eq0'])==2000
    assert float(b['max_abs_error'])<1e-10
    close(min(1,2*(1+min(int(b['le0']),int(b['ge0'])))/2001),a['p_source'])
    close(b['p_source'],a['p_source'])
print('Independent second implementation. All 56 comparisons x 2000 draws verified, max error',max(float(r['max_abs_error']) for r in tables))
for stage in ['early','late']:
    for site in read(audit/'readout_lock.json')['entries']:
        a=read(audit/(site+'-fits.json'))
        f=[t for t in a['rows'] if t['stage']==stage]
        assert len(set(t['queries'] for t in f))==1
        print(site,stage,'queries',f[0]['queries'],'fits',len(f),'summed seconds',sum(t['seconds'] for t in f))
for k in ['dev','score','stats','tails']:
    print(k,(dt((audit/'log'/(k+'.done')).read_text())-dt((audit/'log'/(k+'.claim')).read_text())).total_seconds(),'elapsed seconds to log precision')
print('dev start to tails done (including overhead, partial failure and gaps)',(phases[-1]-phases[1]).total_seconds())
manifest=audit/'shareable.sha256'
assert sha(manifest)=='41f774bb8fa0d017c29c490a41e1449afbc6364e2524c284ca95878b57984335'
lines=manifest.read_text().splitlines()
assert len(lines)==77
for line in lines:
    h,k=line.split('  ',1)
    folder,file=k.split('/',1)
    if folder=='src':f=code/file
    elif folder=='public':f=pub/file if (pub/file).exists() else audit/file
    else:f=audit/k
    assert sha(f)==h,k
print('Server transfer, 77/77 non-private files matched.')
for t in rows(pub/'sensitivity.csv'):
    seeds=json.loads(t['seed_raw'])
    for j,x in enumerate(json.loads(t['leave_seed_out'])):close(x,st.mean(seeds[:j]+seeds[j+1:]))
for ds in read(audit/'readout_lock.json')['entries']:
    x=read(audit/(ds+'-receipt.json'))['diagnostics']
    matching=rows(pub/(ds+'-match.csv'))
    assert len(matching)==12
    for j,pool in enumerate(['ordinary','difficult']):
        bins=[a for a in matching if a['pool']==pool and a['count_group']!='all']
        tt=next(a for a in matching if a['pool']==pool and a['count_group']=='all')
        n=x['queries'];assert sum(int(r['queries']) for r in bins)==n
        for key in ['coverage_selected','log_absolute_mean','log_signed_mean','exact_slot','any_exact','positive_added','negative_added','reverse_pos','multi','below_512']:
            close(sum(float(r[key])*int(r['queries']) for r in bins)/n,tt[key])
        for key,target in [('positive_added','positive_added'),('reverse_pos','prior_reverse_queries'),('multi','simultaneous_multiqueries'),('below_512','below_512')]:
            close(tt[key],x[target]/n)
        close(tt['negative_added'],x['negative_added'][j]/(100*n))
        assert all(int(t['eligible_min'])>=512 for t in bins)
        for r in bins:
            g=next(v for v in rows(pub/'strata.csv') if (v['dataset'],v['pool'],v['stage'],v['stratum'],v['group'])==(ds,pool,'early','count',r['count_group']))
            assert g['queries']==r['queries'] and g['sources']==r['sources']
print('Leave-one-seed checks and both candidate pools across 5 count bins passed.')
print('PASS')
