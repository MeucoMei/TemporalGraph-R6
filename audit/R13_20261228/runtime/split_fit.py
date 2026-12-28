import sys,inspect,time,traceback,os
from pathlib import Path
sys.path.insert(0,'/r13')
import dygformer as dy,run_baselines as rb
from r13_common import *
from types import SimpleNamespace as NS
ds,ci,seed,gpu=sys.argv[1:]
ci,seed=int(ci),int(seed)
need(ds in R10 and (ci,seed) in [(0,1),(0,2),(1,0),(1,1),(1,2)],'invalid task')
path=Path('/job')
args=NS(inputs=Path('/inputs'),frozen=Path('/frozen'),runner=Path('/runner'),reference=Path('/reference'))
pr=Path('/pilot/receipt.json')
pilot=read(pr)
refs=source_fingerprints()
need(refs==read('/devjob/claim.json')['source_hashes']==pilot['source_hashes'],'source changed')
need(pilot['dataset']==ds and pilot['method']=='dygformer' and pilot['status']=='PILOT_ONLY' and pilot['test_arrays_opened'] is False and pilot['selection_uses_test'] is False and [r['config'] for r in pilot['config_pilots']]==dy.GRID and pilot['upstream_commit']==UPSTREAM['dygformer'],'pilot identity')
need(refs['dygformer.py']=='a0738df18c764fdf2f8ca4ecf5afb4928d3c3e3ec2215404508f532c65978a21','dygformer hash')
src=inspect.getsource(dy.fit_dy)
# Retain the complete, unmodified inner body from the hash-pinned model.
body=src[src.index('            root=out/'):src.index('        rows.append(')]
code=src[:src.index('    for ci,cfg')]+f'    for ci,cfg in [({ci},GRID[{ci}])]:\n        cfg_rows=[]\n        for seed in [{seed}]:\n'+body+'    return cfg_rows[0]\n'
ctx=vars(dy).copy()
exec(compile(code,'<single-registered-fit>','exec'),ctx)
with (path/'executed_fit.txt').open('x') as f:f.write(code)
start=time.time()
meta=dict(dataset=ds,method='dygformer',action='dev_shard',index=ci,seed=seed,gpu=int(gpu),config=dy.GRID[ci],source_hashes=refs,worker_sha256=sha(__file__),fit_sha256=sha(path/'executed_fit.txt'),pilot_receipt_sha256=sha(pr),upstream_commit=UPSTREAM['dygformer'],started=start)
save(path/'claim.json',meta)
try:
    x=bind_r10(args,ds,'dev')
    need(x.hashes==pilot['input_hashes'],'inputs mismatch')
    print('START',ds,ci,seed,gpu,start,flush=True)
    out=Path('/devjob')
    row=ctx['fit_dy'](x,Path('/dyglib'),Path('/r6scripts'),out)
    verify_after(x,args)
    need(refs==source_fingerprints(),'source changed during fit')
    check(out/row['checkpoint'],row['sha256'])
    meta.update(status='SINGLE_FIT_COMPLETE',input_hashes=x.hashes,selection_uses_test=False,test_arrays_opened=False,result=row,validation_sha256=sha((out/row['checkpoint']).parent/'validation_ranks.npz'),seconds=time.time()-start,ended=time.time())
    save(path/'receipt.json',meta)
    print('SINGLE_FIT_COMPLETE',ds,ci,seed,flush=True)
except BaseException as exc:
    save(path/'failure.json',dict(meta,error=str(exc),traceback=traceback.format_exc(),seconds=time.time()-start))
    raise
