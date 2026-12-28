"""Collect only complete dev fits. Never release or mount test inputs."""
import sys,ast,inspect,datetime,shutil,time,hashlib,json
from pathlib import Path
from types import SimpleNamespace as NS
sys.path.insert(0,'/r13')
import dygformer as dy,run_baselines as rb
from r13_common import *
data=Path('/out')
jobs=data/'parallel01'
dev=data/'dev_r13_v2'
args=NS(inputs=Path('/inputs'),frozen=Path('/frozen'),runner=Path('/runner'),reference=Path('/reference'))
refs=source_fingerprints()
need(refs['dygformer.py']=='a0738df18c764fdf2f8ca4ecf5afb4928d3c3e3ec2215404508f532c65978a21','wrong execution copy')
def close(a,b):
    need(a.keys()==b.keys(),'metric schema')
    for k in a: np.testing.assert_allclose(a[k],b[k],rtol=0,atol=1e-12)
def collect(ds):
    old=dev/ds/'dygformer'
    cl=read(old/'claim.json')
    need(cl['source_hashes']==refs and cl['dataset']==ds and cl['method']=='dygformer' and cl['action']=='dev' and cl['release_sha256'] is None,'claim identity')
    fail=read(old/'failure.json')
    need(fail['status']=='STOPPED' and fail['error']=="[Errno 17] File exists: '/out/dev_r13_v2/"+ds+"/dygformer/config0/seed1'" and 'FileExistsError' in fail['traceback'] and fail['source_hashes']==refs,'Unexpected serial exit')
    x=bind_r10(args,ds,'dev')
    pr=data/'pilot_repair_v2'/ds/'dygformer/receipt.json'
    pilot=read(pr)
    need(pilot['status']=='PILOT_ONLY' and pilot['dataset']==ds and pilot['method']=='dygformer' and pilot['source_hashes']==refs and pilot['input_hashes']==x.hashes and pilot['test_arrays_opened'] is False and [p['config'] for p in pilot['config_pilots']]==dy.GRID,'pilot changed')
    records=[]
    grid=[]
    oldlog=data/('dev_gpu_v2_'+ds+'.log')
    start=datetime.datetime.strptime(oldlog.open().readline().split()[1],'%Y-%m-%dT%H:%M:%S%z').timestamp()
    ends=[start+fail['seconds']]
    for i,c in enumerate(dy.GRID):
        seeds=[]
        for s in range(3):
            sub=Path('config%d/seed%d'%(i,s))
            path=old/sub
            ck=path/'best.pt'
            val=path/'validation_ranks.npz'
            h=sha(ck)
            hv=sha(val)
            extra={}
            if i==s==0:
                log=oldlog
                extra.update(serial_exit_sha256=sha(old/'failure.json'),handover='Seed 1 directory already claimed by parallel fitter. Seed 0 validated from complete logged epochs and full validation arrays.',seconds=fail['seconds'])
            else:
                d=jobs/('r13p-%s-%d-%d'%(ds,i,s))
                p=read(d/'receipt.json')
                log=d/'train.log'
                need(p['status']=='SINGLE_FIT_COMPLETE' and p['dataset']==ds and p['seed']==s and p['index']==i and p['config']==c and p['method']=='dygformer' and p['source_hashes']==refs and p['pilot_receipt_sha256']==sha(pr) and p['upstream_commit']==UPSTREAM['dygformer'] and not p['selection_uses_test'] and not p['test_arrays_opened'] and p['input_hashes']==x.hashes,'shard identity')
                check('/runtime/split_fit.py',p['worker_sha256'])
                check(d/'executed_fit.txt',p['fit_sha256'])
                inner=inspect.getsource(dy.fit_dy)
                need(inner[inner.index('            root=out/'):inner.index('        rows.append(')] in (d/'executed_fit.txt').read_text(),'inner fit differs')
                need(p['result']['sha256']==h and p['validation_sha256']==hv,'shard data changed')
                extra.update(worker_receipt_sha256=sha(d/'receipt.json'),executed_fit_sha256=p['fit_sha256'],gpu=p['gpu'],seconds=p['seconds'])
                ends.append(p['ended'])
            prefix='%s dygformer %d %d '%(ds,i,s)
            rows=[ast.literal_eval(l[len(prefix):]) for l in log.open() if l.startswith(prefix)]
            need(0<len(rows)<=dy.EPOCHS,'incomplete history')
            best=None
            for ep,row in enumerate(rows):
                need(row['epoch']==ep and row['positives']==x.train_end and row['calibrated_at']=={'sx-askubuntu':16893854.,'sx-superuser':1372363.}[ds] and row['selection']['queries']==int(val_mask(x).sum()),'epoch mismatch')
                need(best is None or ep-best<=dy.PATIENCE,'training past early stop')
                if best is None or row['selection']['mrr'][::-1]>rows[best]['selection']['mrr'][::-1]:best=ep
            need(len(rows)==dy.EPOCHS or len(rows)-best>dy.PATIENCE,'premature stop')
            with np.load(val,allow_pickle=False) as z:
                need(np.array_equal(x.q,z['event_index']),'validation query mismatch')
                r,a,n=[z[k] for k in ('ranks','auc','nll')]
                need(all(y.shape==(len(x.q),2) and np.isfinite(y).all() for y in (r,a,n)) and np.all((1<=r)&(r<=101)) and np.all((a>=0)&(a<=1)),'invalid validation arrays')
                early=aggregate(r,a,n,mask=val_mask(x))
                full=aggregate(r,a,n)
            # Reloaded full-validation microbatches can differ from the selection pass.
            # Preserve both measurements, including any observed numerical difference.
            seed=dict(seed=s,best_epoch=best,selection=early,full_validation=full,history=rows,checkpoint=str(sub/'best.pt'),sha256=h)
            if i or s:
                need(p['result']['history']==rows and p['result']['best_epoch']==best and p['result']['checkpoint']==seed['checkpoint'],'worker/log discrepancy')
                close(p['result']['selection'],early)
                close(p['result']['full_validation'],full)
            seeds.append(seed)
            records.append(dict(index=i,seed=s,log_sha256=sha(log),validation_sha256=hv,best_epoch=best,epochs=len(rows),reloaded_mrr_delta=(np.array(early['mrr'])-rows[best]['selection']['mrr']).tolist(),**extra))
        grid.append(dict(index=i,config=c,seeds=seeds))
    means=[np.mean([v['selection']['mrr'] for v in row['seeds']],axis=0) for row in grid]
    pick=max(range(len(grid)),key=lambda i:(means[i][1],means[i][0],-i))
    verify_after(x,args)
    return dict(**cl,grid=grid,selected=dy.GRID[pick],selected_index=pick,checkpoint_files=[dict(path=v['checkpoint'],sha256=v['sha256'],seed=v['seed']) for v in grid[pick]['seeds']],status='DEVELOPMENT_COMPLETE',pilot_receipt_sha256=sha(pr),input_hashes=x.hashes,upstream_commit=UPSTREAM['dygformer'],selection_uses_test=False,test_arrays_opened=False,seconds=max(ends)-start,scope='POST_R10_EXTENDED_COMPARISON_NOT_NEW_INDEPENDENT_CONFIRMATION',execution='PARALLEL_RECONCILED_FROM_LOGS_AND_ARTIFACTS',fits=records,collector_sha256=sha(__file__),worker_sha256=sha('/runtime/split_fit.py'))
results={}
for ds in R10:
    for method in ('ppr','base3'):rb.verify_dev_receipt(dev/ds/method/'receipt.json',ds,method)
    results[ds]=collect(ds)
    print('6 fits checked',ds,flush=True)
dest=Path('/merged')/'dev'
dest.mkdir(exist_ok=False)
for ds,receipt in results.items():
    for method in ('ppr','base3'):shutil.copytree(dev/ds/method,dest/ds/method)
    d=dest/ds/'dygformer'
    d.mkdir()
    for i in range(2):
        key='config%d'%i
        shutil.copytree(dev/ds/'dygformer'/key,d/key)
    save(d/'receipt.json',receipt)
    for m in rb.METHODS:rb.verify_dev_receipt(dest/ds/m/'receipt.json',ds,m)
print('6 DEVELOPMENT RECEIPTS VERIFIED. No test release created.')
