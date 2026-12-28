"""Validate only the interrupted Super User arm with the unmodified R13 functions."""
import ast,sys,time,traceback,inspect,os
from pathlib import Path as P
from types import SimpleNamespace as NS
sys.path.insert(0,'/r13')
import dygformer as dy,run_baselines as rb
from r13_common import need,check,sha,read,save,verify_after,source_fingerprints,UPSTREAM,R10,bind_r10,val_mask,aggregate,verify_repo
import numpy as np
ds='sx-superuser'
job=P('/out/parallel01/r13p-sx-superuser-0-1')
sub=P('config0/seed1/best.pt')
ck=P('/out/dev_r13_v2')/ds/'dygformer'/sub
args=NS(inputs=P('/inputs'),frozen=P('/frozen'),runner=P('/runner'),reference=P('/reference'))
mode=sys.argv[1]
need(mode in ('preflight','recover'),'unexpected mode')
start=time.time()
dest=P('/result')
def main():
    check('/control/prior.json','c2b1ce4f62c63419e4e899e5ea5ee827491aca0e734c6568c08b89445dc7d160')
    prior=read('/control/prior.json')
    for name,digest in prior['sha256'].items():
        if name.startswith('runs/'):check(P('/out')/name[5:],digest)
        else:check(P('/')/name,digest)
    snap=read('/audit/snapshot.json')
    check('/audit/original_files.json',snap['file_manifest_sha256'])
    check('/audit/interrupted_docker.log',snap['log_sha256'])
    check(job/'train.log',snap['log_sha256'])
    check(ck,snap['sha256'])
    need(not (job/'receipt.json').exists() and not (ck.parent/'validation_ranks.npz').exists(),'unexpected completion')
    claim=read(job/'claim.json')
    pilot=P('/out/pilot_repair_v2')/ds/'dygformer/receipt.json'
    check(pilot,claim['pilot_receipt_sha256'])
    pr=read(pilot)
    refs=source_fingerprints()
    need(claim['source_hashes']==refs==pr['source_hashes']==read(ck.parents[2]/'claim.json')['source_hashes'],'provenance')
    need(claim['action']=='dev_shard' and claim['dataset']==ds and claim['method']=='dygformer' and claim['index']==0 and claim['seed']==1 and claim['config']==dy.GRID[0],'arm')
    need(pr['status']=='PILOT_ONLY' and pr['dataset']==ds and pr['method']=='dygformer' and not pr['selection_uses_test'] and not pr['test_arrays_opened'] and [i['config'] for i in pr['config_pilots']]==dy.GRID,'pilot')
    need(pr['upstream_commit']==claim['upstream_commit']==UPSTREAM['dygformer'],'upstream')
    check('/runtime/split_fit.py',claim['worker_sha256'])
    check(job/'executed_fit.txt',claim['fit_sha256'])
    inner=inspect.getsource(dy.fit_dy)
    need(inner[inner.index('            root=out/'):inner.index('        rows.append(')] in (job/'executed_fit.txt').read_text(),'fit body')
    verify_repo('/base3','base3')
    for d in R10:
        for method in ('base3','ppr'):
            rb.verify_dev_receipt(P('/out/dev_r13_v2')/d/method/'receipt.json',d,method)
    x=bind_r10(args,ds,'dev')
    need(x.hashes==pr['input_hashes'],'dev hashes')
    rows=[];best=None;mask=val_mask(x);qearly=int(mask.sum())
    # Independently count positives with no legal past target under frozen DirectedTAM.
    from collections import defaultdict
    ends=np.r_[np.flatnonzero(np.diff(x.ts[:x.train_end]))+1,x.train_end]
    visible=set();left=0;zero=0
    for right in ends:
        if len(visible)<=right-left+1:
            forbidden=defaultdict(set)
            for u,v in zip(x.src[left:right],x.dst[left:right]):forbidden[u].update((u,v))
            zero+=sum(visible.issubset(forbidden[u]) for u in x.src[left:right])
        visible.update(x.dst[left:right])
        left=right
    slots=8*(x.train_end-zero)
    print('full prefix, positives with no legal target, effective negatives',x.train_end,zero,slots)
    lines=(job/'train.log').read_text().splitlines()
    need(lines[0].split()[:5]==['START',ds,'0','1','2'] and float(lines[0].split()[5])==claim['started'],'original start')
    prefix=ds+' dygformer 0 1 '
    for ep,line in enumerate(lines[1:]):
        need(line.startswith(prefix),'log prefix')
        r=ast.literal_eval(line[len(prefix):])
        need(r['epoch']==ep and r['positives']==x.train_end and r['negative_slots']==slots and r['batches']==3881 and r['calibrated_at']==1372363. and r['selection']['queries']==qearly,'epoch scope')
        need(best is None or ep-best<=dy.PATIENCE,'late stop')
        rows.append(r)
        if best is None or r['selection']['mrr'][::-1]>rows[best]['selection']['mrr'][::-1]:best=ep
    need(len(rows)==23 and best==17 and len(rows)-1-best==dy.PATIENCE==5,'early stop')
    torch,_,arch,merge=dy.imports(P('/dyglib'),P('/r6scripts'),x)
    if mode=='preflight':
        need(torch.cuda.device_count()==0,'CPU preflight GPU exposure')
        device='cpu'
    else:
        pre=read('/audit/cpu_validation.json')
        need(pre['status']=='PREFLIGHT_PASS' and pre['checkpoint_sha256']==sha(ck) and pre['input_hashes']==x.hashes and pre['script_sha256']==sha(__file__),'preflight changed')
        device=dy.gpu_check(torch)
        need('RTX 3090' in torch.cuda.get_device_name(0),'device mismatch')
    dy.seed_everything(torch,1)
    model,data=dy.make_model(x,dy.GRID[0],arch,merge,torch,device)
    state=torch.load(ck,map_location=device,weights_only=True)
    model.load_state_dict(state,strict=True)
    need(all(bool(torch.isfinite(v).all()) for v in state.values()),'checkpoint has nonfinite tensor')
    model.eval()
    verify_after(x,args)
    info=dict(dataset=ds,config_index=0,seed=1,checkpoint_sha256=sha(ck),input_hashes=x.hashes,train_log_sha256=sha(job/'train.log'),claim_sha256=sha(job/'claim.json'),script_sha256=sha(__file__),original_worker_sha256=claim['worker_sha256'],original_fit_sha256=claim['fit_sha256'],epochs=len(rows),best_epoch=best,last_epoch=rows[-1]['epoch'],zero_risk_positives=zero,nominal_slots=8*x.train_end,valid_slots=slots,early_queries=qearly,full_queries=len(x.q),training_performed=False,test_arrays_opened=False,strict_load=True,state_entries=len(state),torch_version=str(torch.__version__),device=device,started=start)
    if mode=='preflight':
        save(dest/'cpu_validation.json',dict(info,status='PREFLIGHT_PASS',ended=time.time()))
        print('PREFLIGHT_PASS',qearly,len(x.q),best,len(rows),len(state))
        return
    need(not (dest/'validation_ranks.npz').exists(),'duplicate ranks')
    save(dest/'validation_claim.json',dict(info,gpu_index=int(sys.argv[2]),preflight_sha256=sha('/audit/cpu_validation.json')))
    print('VALIDATION_ONLY_BEGIN',time.time(),len(x.q),'no training')
    t0=time.perf_counter()
    r,a,n=dy.score_queries(x,model,torch)
    elapsed=time.perf_counter()-t0
    need(all(y.shape==(len(x.q),2) and np.isfinite(y).all() for y in (r,a,n)) and ((r>=1)&(r<=101)&(r*2==np.round(r*2))).all() and ((a>=0)&(a<=1)).all(),'invalid arrays')
    check(ck,info['checkpoint_sha256']);verify_after(x,args)
    need(refs==source_fingerprints(),'changed code')
    path=dest/'validation_ranks.npz'
    with path.open('xb') as f:np.savez_compressed(f,event_index=x.q,ranks=r,auc=a,nll=n)
    with np.load(path,allow_pickle=False) as f:
        for k,v in [('event_index',x.q),('ranks',r),('auc',a),('nll',n)]:need(np.array_equal(f[k],v),'persisted array mismatch')
    result=dict(seed=1,best_epoch=best,selection=aggregate(r,a,n,mask=mask),full_validation=aggregate(r,a,n),history=rows,checkpoint=str(sub),sha256=sha(ck))
    recovery=dict(info,status='FULL_VALIDATION_RECOVERED',validation_sha256=sha(path),gpu_index=int(sys.argv[2]),claim=sha(dest/'validation_claim.json'),seconds_scoring=elapsed,epoch_seconds_original=sum(t['seconds']+t['validation_seconds'] for t in rows),original_container_exit=255,original_job_receipt_missing=True,interruption_audit_sha256=sha('/control/prior.json'),early_mrr_delta=(np.asarray(result['selection']['mrr'])-rows[best]['selection']['mrr']).tolist(),cost_note='Shard seconds include downtime between original start and validation recovery. Interrupted partial evaluation cost is unknown. Use separate measured components for compute.',ended=time.time())
    recovery['seconds']=recovery['ended']-start
    save(dest/'recovery.json',recovery)
    receipt=dict(claim)
    receipt.update(status='SINGLE_FIT_COMPLETE',execution='ORIGINAL_TRAINING_PLUS_RECOVERED_FULL_VALIDATION',input_hashes=x.hashes,selection_uses_test=False,test_arrays_opened=False,result=result,validation_sha256=sha(path),seconds=recovery['ended']-claim['started'],ended=recovery['ended'],recovery_sha256=sha(dest/'recovery.json'),recovery=recovery)
    save(dest/'receipt.json',receipt)
    print('FULL_VALIDATION_RECOVERED',elapsed,sha(path))
if __name__=='__main__':
    try:main()
    except Exception:
        save(dest/'failure.json',dict(phase=mode,traceback=traceback.format_exc(),started=start,ended=time.time()))
        raise
