"""Read-only reconciliation of R13 serial handovers and parallel fit bodies.
Run with Python 3 from the final R13 recovery root. No code from fitted jobs is executed.
"""
from pathlib import Path as P
import json, hashlib

def sha(p):
    return hashlib.sha256(P(p).read_bytes()).hexdigest()
def load(p):
    return json.loads(P(p).read_bytes())
def check(flag):
    if not flag:
        raise RuntimeError('fit provenance mismatch')

j=P('runs/parallel01')
file=P('execution_kit_v2/dygformer.py')
check(sha(file)=='a0738df18c764fdf2f8ca4ecf5afb4928d3c3e3ec2215404508f532c65978a21')
src=file.read_text()
src=src[src.index('def fit_dy('):src.index('def test_dy(')]
body=src[src.index('            root=out/'):src.index('        rows.append(')]
worker=sha('runtime/split_fit.py')
collector=sha('runtime/collect_parallel01.py')
check(worker=='2f972de688a1cd139bd7c389a1eb4e5ab73916825d5f3ac3bcd2316120612ab5')
check(collector=='af48b5a805db50bb50a38163ed5aa7e0005f750ad498cb6cee2172eb76da9201')
print('Verified original worker, collector and model sources')
for ds in ['sx-askubuntu','sx-superuser']:
    path=j/'verified/dev'/ds/'dygformer/receipt.json'
    r=load(path)
    check(sha(path)==load('locked/release.json')['entries'][ds+'/dygformer']['receipt_sha256'])
    check(worker==r['worker_sha256'] and collector==r['collector_sha256'])
    check([(x['index'],x['seed']) for x in r['fits']]==[(i,k) for i in range(2) for k in range(3)])
    for z in r['fits']:
        ci,seed=z['index'],z['seed']
        check(z['reloaded_mrr_delta']==[0.,0.])
        if not(ci or seed):
            print(ds,ci,seed,'SERIAL_HANDOVER','delta=0,0')
            continue
        job=j/('r13p-%s-%d-%d'%(ds,ci,seed))
        code=src[:src.index('    for ci,cfg')]+f'    for ci,cfg in [({ci},GRID[{ci}])]:\n        cfg_rows=[]\n        for seed in [{seed}]:\n'+body+'    return cfg_rows[0]\n'
        c=load(job/'claim.json')
        check((job/'executed_fit.txt').read_text()==code)
        check(sha(job/'executed_fit.txt')==c['fit_sha256']==z['executed_fit_sha256'])
        check(c['worker_sha256']==worker and c['dataset']==ds and c['index']==ci and c['seed']==seed)
        print(ds,ci,seed,'PARALLEL_BODY_MATCH','delta=0,0')
print('PASS')
