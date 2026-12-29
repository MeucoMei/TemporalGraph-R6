"""Integrity gate. Verify both frozen inputs before statistics. No refit or rescore."""
import csv,sys,lock
from history import *
def verify_private():
    st=stamp();pin=lock.check()
    for site in keys:
        r=read(root/(site+'_test.json'))
        p=priv/(site+'.npz');a,meta,cuts=ingest(site)
        assert r['site']==site and r['phase']=='test' and r['rows_sha256']==filehash(p)
        assert r['lock']==pin and r['start']>read(root/'lock.json')['time'] and r['end']>r['start']
        assert read(root/(site+'_fit.json'))['end']<read(root/'lock.json')['time']
        assert r['queries']==meta['warm_first_role_unique'][2] and r['candidate_sizes'][0]>100
        assert r['senders']==meta['warm_senders'][2] and r['previous_cut']<r['first_time']
        with np.load(p,allow_pickle=False) as z:
            u,v,t=z['u'],z['v'],z['t']
            assert len(u)==r['queries'] and len(np.unique(u))==r['senders']
            assert (np.diff(t)>=0).all() and (u!=v).all()
            for k in ('brm','globalmix','det','xbrm'):
                b='xbase' if k=='xbrm' else 'base'
                assert (z[b][:,0]-z[k][:,0]).max()<=.1+1e-10
            q=hashlib.sha256()
            for row in zip(t,u,v):digest(q,row)
            assert q.hexdigest()==r['query_sha256']
            # Independent raw-history replay, no call to the production state or predictors.
            rec=set();out={};expected=[];count=0;slots=0
            from itertools import groupby
            for ti,grp in groupby(a.tolist(),key=lambda e:e[2]):
                pairs={(i,j) for i,j,tj in grp}
                if ti>=r['first_time']:
                    ss=set()
                    for i,j in sorted(pairs):
                        if i in out and j in rec and j not in out[i]:
                            expected.append((ti,i,j));ss.add(i)
                    count+=len(ss)
                    slots+=sum(len(rec)-len(out[i])-int(i in rec) for i in ss)
                for i,j in pairs:
                    rec.add(j);out.setdefault(i,set()).add(j)
            assert expected==list(zip(t,u,v)) and count==r['lists'] and slots==r['scored_slots']
        for key in ('','x_'):
            for meth in ['brm','det','global']:
                assert r['safety'][key+'max_'+meth+'_loss']['max']<=.1+1e-10
    return dict(start=st,end=stamp(),lock_sha256=pin,sites=list(keys),status='PASS',
        tests={s:filehash(root/(s+'_test.json')) for s in keys},integrity=filehash(Path(__file__)))
def verify_aggregates():
    from statistics6 import METHODS,ENDPOINTS
    r=read(root/'stats.json');g=read(root/'gate.json')
    assert g['status']=='PASS' and g['lock_sha256']==filehash(root/'lock.json')
    for f,h in read(root/'lock.json')['binding']['sha256'].items():assert filehash(root/f)==h
    assert r['script_sha256']==filehash(root/'statistics6.py')
    for f,h in r['outputs'].items():assert filehash(root/f)==h
    for site in keys:
        p=root/(site+'_test.json')
        assert g['tests'][site]==filehash(p)
        assert read(p)['rows_sha256']==r['sites'][site]['input_sha256']
        assert read(p)['queries']==r['sites'][site]['n']
    rows=list(csv.DictReader((root/'metrics.csv').open()))
    m={(a['site'],a['method']):float(a['mrr']) for a in rows}
    assert len(rows)==26 and set(m)=={(k,a) for k in keys for a in METHODS}
    c=list(csv.DictReader((root/'contrasts.csv').open()))
    assert len(c)==22 and [(a['site'],a['family'],a['left'],a['right']) for a in c]==[(k,*e) for k in keys for e in ENDPOINTS]
    for a in c:
        s=a['site'];d=m[s,a['left']]-m[s,a['right']]
        assert abs(d-float(a['estimate']))<1e-12
        assert abs(d-float(a['sd'])*float(a['critical'])-float(a['lower']))<1e-12
        assert abs(d+float(a['sd'])*float(a['critical'])-float(a['upper']))<1e-12
        assert bool(int(a['pass']))==(float(a['lower'])>0 and float(a['p_holm'])<.05)
    for fam in ['primary','secondary']:
        rr=sorted([a for a in c if a['family']==fam],key=lambda a:float(a['p']))
        adjust=0.
        for j,a in enumerate(rr):
            adjust=min(1.,max(adjust,(len(rr)-j)*float(a['p'])))
            assert abs(float(a['p_holm'])-adjust)<1e-12
        assert sum(int(a['pass']) for a in rr)==r[fam+'_passed']
    assert (r['primary_passed']==4)==(r['decision']=='SUPPORTED')==r['all_primary_pass']
    print('Verified',r['decision'],r['primary_passed'],r['secondary_passed'])
if __name__=='__main__':
    assert not sys.flags.optimize
    if sys.argv[1:]==['--private']:
        gate=verify_private()
        write(root/'gate.json',gate)
        import statistics6
        statistics6.main(priv/'digg.npz',priv/'slashdot.npz',root)
        write(root/'statistics_receipt.json',dict(begin=gate['end'],end=stamp(),stats=filehash(root/'stats.json')))
    verify_aggregates()
