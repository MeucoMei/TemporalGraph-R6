"""Reconcile the public R13-C results without private inputs. Python 3.11+.
Run from a byte-preserving checkout. Optional arguments: R10 results, R13 repo root.
Bootstrap distributions are not recoverable from public summaries.
"""
from pathlib import Path as P
import json, hashlib, csv, itertools, statistics, sys
if not __debug__:
    raise RuntimeError('assertions must be enabled')
a=P(__file__).resolve().parent
root=a.parents[1]
r=root/'results/R13C_20261228'
ten=P(sys.argv[1]) if len(sys.argv)>1 else root/'results/R10_Causal_Run05_20261213'
base=P(sys.argv[2]) if len(sys.argv)>2 else root
b=base/'results/R13_20261228'
def J(f):return json.loads(f.read_bytes())
def C(f):
    with f.open(newline='',encoding='utf8') as fp:return list(csv.DictReader(fp))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def close(x,y,eps=1e-10):assert abs(x-y)<=eps,(x,y)
pins=J(a/'bindings.json')
assert sha(a/'bindings.json')=='a43d53470d26a7210e35c825a11149c432e9bedc2c60209970b091141151937e'
assert sha(root/'protocol/R13C_20261228_CN.md')==pins['protocol_sha256']
assert sha(ten/'metrics.csv')=='c611afcb5c5a90567e7a7b48349829803d5d8c116de6afb8d6c4ecea0ad0ac2e'
assert sha(ten/'release.json')==pins['R10_release']
old=base/'audit/R13_20261228'
assert sha(old/'release.json')==pins['R13_release'] and sha(old/'audit.json')==pins['R13_audit']
assert sha(b/'descriptive.csv')==pins['R13_description']
assert sha(b/'metrics.csv')=='ee382a59c4524b8acd9d83ac7b36753aacf0cdff33efaf1fcbf55cf8bc2ba5ee'
assert sha(b/'development.json')=='51cea103778bd28c760afe7a84f23dbec5b1f2f920f568c4126d1955978da37b'
assert sha(b/'tests.json')=='941306ebbc236ff6030d21d2412aa41e225d1a5789ef165644dcf015039f8844'
history=J(old/'audit.json')
assert history['audit']['all_tests_verified.json']['receipts']==pins['R13_tests']
assert history['audit']['lock_verified.json']['checks']==pins['R13_dev']
complete=J(a/'completion.json')
for file,h in complete['outputs_sha256'].items():
    assert sha((r if file.startswith('paired.') else a)/file)==h
q=J(a/'admission.json')
p=J(r/'paired.json')
assert q['bindings']==pins and sha(a/'paired.py')==q['driver_sha256']
assert p['admission_sha256']==sha(a/'admission.json')
assert q['status']=='BOTH_DATASETS_PASS' and q['sha256_files_before']==complete['sha256_files_verified_after']
assert p['R13_original_paired']=='BLOCKED' and p['holm_family']==12 and p['independent_confirmation'] is False
assert p['draws']==2000 and p['seed_per_endpoint']==9831 and p['interval_level']==.95
ds=['sx-askubuntu','sx-superuser']
ms=['ppr','base3','dygformer']
pools=['ordinary','difficult']
keys=list(itertools.product(ds,ms,pools))
z=p['paired_endpoints']
tab=C(r/'paired.csv')
assert [(x['dataset'],x['baseline'],x['pool']) for x in z]==keys and len(tab)==12
prior=C(ten/'metrics.csv'); baselines=C(b/'metrics.csv')
raw={(x['dataset'],x['baseline'],x['pool']):float(x['D_minus_baseline']) for x in C(b/'descriptive.csv')}
adj=0.
for j,i in enumerate(sorted(range(12),key=lambda i:z[i]['p_source'])):
    x=z[i]
    adj=min(1.,max(adj,x['p_source']*(12-j)))
    close(x['p_holm'],adj,1e-15)
for (d,m,pool),x,line in zip(keys,z,tab,strict=True):
    for col,value in x.items():
        assert line[col]==str(value)
    D=sorted((int(t['seed']),float(t['mrr'])) for t in prior if (t['dataset'],t['arm'],t['pool'])==(d,'D',pool))
    B=sorted((t['seed'],float(t['mrr'])) for t in baselines if (t['dataset'],t['method'],t['pool'])==(d,m,pool))
    assert [s for s,_ in D]==[0,1,2]
    assert [s for s,_ in B]==(['0','1','2'] if m=='dygformer' else [''])
    if len(B)==1:B=B*3
    fac=.98 if pool=='ordinary' else 1
    for i in range(3):
        close(D[i][1]-B[i][1],x['seed_raw'][i])
        close(D[i][1]-fac*B[i][1],x['seed_effects'][i])
    close(statistics.mean(x['seed_effects']),x['effect'])
    close(statistics.mean(x['seed_raw']),x['raw_mrr_diff'])
    close(raw[d,m,pool],x['raw_mrr_diff'])
    assert x['clusters']==q['datasets'][d]['clusters']
    assert all(x[k][0]<=x[k][1] for k in ['source_ci','cross_ci'])
    verdict=(x['effect']>=(0 if pool=='ordinary' else .005) and min(x['seed_effects'])>0
             and x['source_ci'][0]>0 and x['cross_ci'][0]>0 and x['p_holm']<.05)
    assert x['pass']==verdict
assert p['passed']==sum(x['pass'] for x in z)
events=history['events']
lock=history['audit']['lock_verified.json']
assert lock['no_test_mount'] and lock['sha256']==pins['R13_release']
dev=J(b/'development.json');tests=J(b/'tests.json')
release=J(old/'release.json')
for d,m in itertools.product(ds,ms):
    key=d+'/'+m
    def event(state):
        matches=[e for e in events if e.get('dataset')==d and e.get('method')==m and e['state']==state]
        assert len(matches)==1
        return matches[0]
    dispatch=event('LOCKED_TEST_DISPATCH');done=event('LOCKED_TEST_VERIFIED')
    assert lock['time']<dispatch['at']<done['at'] and done['sha256']==pins['R13_tests'][key]
    t=tests[key];v=dev[key]
    assert not v['test_arrays_opened'] and not t['selection_uses_test']
    assert t['selected']==v['selected']==release['entries'][key]['selected']
    if m=='dygformer':
        assert v['worker_sha256']==sha(old/'runtime/split_fit.py')
        assert v['collector_sha256']==sha(old/'runtime/collect_parallel01.py')
        assert len(v['fits'])==6 and all(e['reloaded_mrr_delta']==[0,0] for e in v['fits'])
        axes=[tuple(statistics.mean(s['selection']['mrr'][j] for s in g['seeds']) for j in [1,0]) for g in v['grid']]
    else:
        axes=[tuple(g['selection']['mrr'][::-1]) for g in v['grid']]
    assert v['selected_index']==max(range(len(axes)),key=lambda i:axes[i])
assert history['validation']['training_performed'] is False
assert history['validation']['early_mrr_delta']==[0,0]
print('PUBLIC_RECONCILIATION_PASS',p['passed'],'of',len(z),'post hoc endpoints passed')
print('36 seed contrasts, 12 Holm decisions, 6 selections and unique dispatches, 12 unchanged DyGFormer early MRRs')
print('The two intervals and source-tail p values require the private paired data for recomputation.')
