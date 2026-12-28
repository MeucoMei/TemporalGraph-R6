"""R13-C 1.0. CPU only. Run in the isolated container described in the audit.
No scoring, ranking of D, inference or learning. Fail closed before any bootstrap.
"""
from pathlib import Path as P
from types import SimpleNamespace
from datetime import datetime, timezone
import hashlib, json, csv, os, sys, resource, time
import numpy as np

start = time.monotonic()
def now():
    return datetime.now(timezone.utc).isoformat()
def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)
def sha(path):
    with P(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def read(path):
    return json.loads(P(path).read_bytes())
def dump(name, data):
    with (P('/out')/name).open('x') as f:
        json.dump(data, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write('\n')
def rows(path):
    with P(path).open(newline='') as f:
        return list(csv.DictReader(f))
checked = {}
def pin(path, expected):
    path = P(path)
    require(sha(path) == expected, 'digest mismatch: '+str(path))
    checked[path] = expected
    return path
def verify_again():
    for f,h in checked.items():
        require(sha(f) == h,'changed input: '+str(f))
def close(a,b,tol,why):
    require(np.allclose(a,b,atol=tol,rtol=0), why)
    return float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
def log(tag):
    print(now(),tag,flush=True)
def config_proof(history,top,dy):
    scores = [r['selection']['mrr'] if dy else r['selection_mrr'] for r in history]
    require([r['epoch'] for r in history]==list(range(len(history))), 'epoch gap')
    best = max(range(len(history)),key=lambda i: (scores[i][1],scores[i][0],-i))
    require(top==best and len(history)==min(best+6,50),'validation optimum or stopping rule')
    return dict(epochs=len(history),best_epoch=best,early_mrr=scores[best])
def check_risk(x):
    # Independently check both original pools without building or scoring a new pool.
    n=x.nodes
    fs=np.full(n,np.inf); fd=fs.copy()
    np.minimum.at(fs,x.src,x.ts); np.minimum.at(fd,x.dst,x.ts)
    pairs=x.src*n+x.dst
    keys,first=np.unique(pairs,return_index=True)
    earliest=x.ts[first]
    for j in range(0,len(x.q),1024):
        q=x.q[j:j+1024]; t=x.ts[q]; u=x.src[q]; v=x.dst[q]
        require(np.all((fs[u]<t)&(fd[v]<t)) and
                np.array_equal(first[np.searchsorted(keys,pairs[q])],q),'not first directed warm query')
        neg=x.cand[j:j+len(q)].reshape(len(q),-1)
        require(np.all(fd[neg]<t[:,None]), 'cold negative')
        k=u[:,None]*n+neg
        ii=np.minimum(np.searchsorted(keys,k),len(keys)-1)
        require(np.all((keys[ii]!=k)|(earliest[ii]>t[:,None])), 'prior or simultaneous outgoing negative')
    return int(len(x.q)*200)

W=P('/work'); O=P('/r10'); K=P('/r13')
args=SimpleNamespace(inputs=P('/inputs'),frozen=P('/frozen'),runner=P('/runner'),reference=P('/reference'))
started=now()
log('BEGIN_SOURCE_AND_RELEASE_CHECK')
require(os.environ.get('CUDA_VISIBLE_DEVICES')=='' and os.environ.get('NVIDIA_VISIBLE_DEVICES')=='void'
        and not list(P('/dev').glob('nvidia*')),'device isolation')
pins=read(pin(W/'bindings.json','a43d53470d26a7210e35c825a11149c432e9bedc2c60209970b091141151937e'))
pin(W/'protocol.md',pins['protocol_sha256'])
r10=read(pin(O/'release.json',pins['R10_release']))
r13=read(pin('/locks/release.json',pins['R13_release']))
require(r10['status']=='TEST_RELEASED' and r13['status']=='R13_BASELINE_TEST_RELEASED'
    and r10['selection_uses_test'] is False and r13['selection_uses_test'] is False
    and r13['test_design_after_r10_results'] and r13['reference_commit']=='ebeb93672f29a6f3c3577961a82da9cf8c267d04','release scope')
for name,h in r13['source_hashes'].items():
    pin(K/name,h)
for name,h in r10['identity']['frozen_r10_sx_identity'].items():
    pin(args.frozen/name,h)
for name,h in pins['upstream'].items():
    pin(P('/')/name,h)
for name,key in [('r10c_runner.py','r10c_adapter_sha256'),('calibration.py','r10c_calibration_code_sha256')]:
    pin(args.runner/name,r10['identity'][key])
pin(args.reference/'training_contract.json',r10['identity']['r10c_training_contract_sha256'])
pin(args.frozen/'source/readout.py','7302aa0fbacb0cccf22588257e349ed6a870e4b72f50df35cc2defd0a4e36a3a')
pin(K/'r10_published_mrr.csv',pins['R13_mrr'])
pin('/description/descriptive.csv',pins['R13_description'])
pub=P('/published')
sums={s.split(maxsplit=1)[1]:s.split()[0] for s in pin(pub/'SHA256SUMS',pins['R10_public_manifest']).read_text().splitlines()}
manifest=read(pin(pub/'results/private_sha256_manifest.json',pins['R10_private_manifest']))
require(sums['results/private_sha256_manifest.json']==pins['R10_private_manifest'] and
        sums['results/release.json']==pins['R10_release'],'R10 manifest linkage')
pin(O/'metrics.csv',sums['results/metrics.csv'])
for name,h in sums.items():
    if name.startswith('receipts/') and '/pilot/' not in name:
        pin(O/name[len('receipts/'):],h)
dev_checks=read(pin('/devchecks.json',pins['R13_dev']))
require(dev_checks['status']=='DEVELOPMENT_CHECKS_COMPLETE' and dev_checks['test_released'] is False
        and len(dev_checks['hashes'])==38,'development checks')
for name,h in dev_checks['hashes'].items():
    pin(P('/family')/name,h)
sys.path.insert(0,str(K))
import compare_locked as old
from r13_common import R10, UPSTREAM, bind_r10, verify_after, val_mask, source_fingerprints
require(r13['source_hashes']==source_fingerprints() and set(r13['entries'])==set(pins['R13_tests'])==
        {ds+'/'+m for ds in R10 for m in old.METHODS}, 'incomplete family')
require(set(r10['datasets'])==set(R10) and old.POOLS==('ordinary','difficult'),'R10 scope')
prior={(a['dataset'],a['pool']):np.array([float(a['seed'+str(i)]) for i in range(3)])
       for a in rows(K/'r10_published_mrr.csv') if a['arm']=='D'}
orig={(a['dataset'],a['pool'],int(a['seed'])):float(a['mrr'])
      for a in rows(O/'metrics.csv') if a['arm']=='D'}
desc={(a['dataset'],a['baseline'],a['pool']):a for a in rows('/description/descriptive.csv')}
require(len(prior)==4 and len(orig)==12 and len(desc)==12,'missing published means')
recs={}
for key,e in r13['entries'].items():
    ds,m=key.split('/')
    require(e['receipt']=='/family/dev/'+key+'/receipt.json' and e['test_out']=='/family/test/'+key,'lock path')
    dev=old.verify_dev_receipt(pin(e['receipt'],e['receipt_sha256']),ds,m)
    root=P(e['test_out'])
    tr=read(pin(root/'receipt.json',pins['R13_tests'][key]))
    claim=read(root/'claim.json')
    require(tr['status']=='LOCKED_TEST_COMPLETE' and tr['action']=='test' and tr['dataset']==ds
        and tr['method']==m and tr['upstream_commit']==UPSTREAM.get(m)
        and tr['selection_uses_test'] is False and tr['test_arrays_opened'] is True
        and tr['release_sha256']==pins['R13_release'] and tr['source_hashes']==r13['source_hashes']
        and tr['selected']==dev['selected']==e['selected']
        and tr['input_hashes']=={k:v for k,v in R10[ds].items() if k.endswith('.npz')}
        and all(tr[k]==v for k,v in claim.items()),'invalid baseline receipt')
    names=['seed%d_ranks.npz'%i for i in range(3)] if m=='dygformer' else ['deterministic_ranks.npz']
    require([a['seed'] for a in tr['test_results']]==([0,1,2] if m=='dygformer' else [None]) and
        [a['path'] for a in tr['rank_files']]==names,'seed mapping')
    for a in tr['rank_files']:
        pin(root/a['path'],a['sha256'])
    recs[key]=(dev,tr,root)
for ds in R10:
    relative=ds+'/test_metrics_PRIVATE.npz'
    h=manifest[relative]
    ev=read(O/ds/'test_evaluation.json')
    require(ev['status']=='COMPLETE' and ev['metrics_sha256']==h and ev['release_sha256']==pins['R10_release']
        and ev['fits_after_release']==0 and ev['test_queries']==R10[ds]['qt'],'metric receipt')
    pin(O/relative,h)
log('LOCKS_SOURCES_RECEIPTS_AND_FILE_DIGESTS_OK')
validated={}; cached={}; selections={}
for ds,meta in R10.items():
    log('CHECK_INPUTS '+ds)
    dp=O/ds
    lock=r10['datasets'][ds]
    pin(args.inputs/ds/'input.json',lock['input_sha256'])
    for rel,h in meta.items():
        if rel.endswith('.npz'):
            pin(args.inputs/ds/rel,h)
    v=bind_r10(args,ds,'dev')
    x=bind_r10(args,ds,'sealed_test')
    rr=x.runner
    require(rr.frozen.identity()==r10['identity'] and tuple(rr.frozen.SEEDS)==(0,1,2)
            and rr.frozen.ENGINE[rr.CAUSAL_SOURCE]==rr.CAUSAL_NEW,'runner identity')
    for name,h in rr.frozen.ENGINE.items():
        pin(P('/r6scripts')/name,h)
    for name,h in rr.frozen.SOURCE.items():
        pin(args.frozen/'source'/name,h)
    require(all(np.array_equal(getattr(x,key)[:x.val_end],getattr(v,key)) for key in ['src','dst','ts']),
            'event prefix divergence')
    early=val_mask(v)
    early_count=int(early.sum())
    risks={'dev':check_risk(v),'sealed_test':check_risk(x)}
    cal=read(args.reference/'receipts'/(ds+'.json'))['calibration']
    tcal=cal['t_cal_seconds']
    rp=dp/'readouts'
    readouts=read(pin(rp/'receipt.json',lock['readout_receipt_sha256']))
    require(readouts['fits']==11 and readouts['test_scores_read'] is False and readouts['status']=='PASS','readout receipt')
    history_fits=read(pin(rp/'history.json',readouts['history_sha256']))
    require(set(history_fits)=={'H_B','H_D'} and all(z['converged'] for z in history_fits.values()),'history fits')
    tgn=[]; tgslots=set()
    for seed in range(3):
        key='seed'+str(seed)
        base=dp/key
        ve=read(pin(base/'validation_export.json',lock['exports'][str(seed)]))
        f=read(pin(base/'fit_receipt.json',ve['fit_sha256']))
        ident=f['identity']
        require(ve['status']=='PASS' and ve['identity']==ident and ve['exact_parity'] and not ve['test_scores_read']
            and ident['seed']==seed and ident['dataset']==ds and ident['r10_identity']==r10['identity']
            and ident['input_sha256']==meta['parent'] and ident['method']=='fixed_50pct'
            and f['status']=='FIT_AND_VALIDATION_COMPLETE' and ident['config']['training_negatives']==8,'TGN fit origin')
        readout=read(pin(rp/(key+'.json'),readouts['seed_sha256'][str(seed)]))
        require(readout['export_sha256']==lock['exports'][str(seed)] and not readout['test_scores_read']
            and readout['early_queries']==early_count and readout['cutoff']==v.ts[v.q[len(v.q)//2]]
            and set(readout['fits'])=={'T','B','D'} and all(b['converged'] for b in readout['fits'].values()),'readout binding')
        ex=read(base/'test_export.json')
        claim=read(pin(base/'test_claim.json',ex['test_claim_sha256']))
        require(ex['status']=='COMPLETE' and ex['queries']==len(x.q) and claim['dataset']==ds and claim['seed']==seed
            and claim['release_sha256']==ex['release_sha256']==pins['R10_release'] and ex['no_neural_fit']
            and ex['test_logits_sha256']==manifest[ds+'/'+key+'/test_logits_PRIVATE.npz'],'test order')
        h=f['epochs']
        ca=f['r10c_calibration_binding']
        require(ca['all_sampler_instances_match_receipt'] and ca['status']=='PASS' and
            ca['calibration']['t_cal_seconds']==tcal and len(ca['sampler_instances'])==len(h)
            and all(u['exact_receipt_match'] and u['before_negative_selection_at_timestamp']
                    and u['calibration_timestamp_seconds']==tcal and u['scale']==cal['scale']
                    for u in ca['sampler_instances']),'TGN calibration')
        require(all(e['positive_count']==meta['n'] and e['loss_negative_slots']==8*(meta['n']-e['zero_risk_positives'])
                    for e in h),'negative slot accounting')
        tgslots.update(e['loss_negative_slots'] for e in h)
        tgn.append(dict(seed=seed,**config_proof(h,f['best_epoch'],False),config=ident['config'],
                        zero_risk=sorted(set(e['zero_risk_positives'] for e in h)),
                        repeated=sorted(set(e['positions_repeated_in_small_pool'] for e in h))))
    require(len(tgslots)==1,'TGN slot count stability')
    sel=dict(TGN=tgn,early_validation_queries=early_count,calibration_s=tcal,
             nominal_slots=8*meta['n'],valid_slots_per_epoch=next(iter(tgslots)))
    stored={}; tests={}; base_err=[]
    for method in old.METHODS:
        dev,tr,root=recs[ds+'/'+method]
        grid=[]
        for i,g in enumerate(dev['grid']):
            if method=='dygformer':
                fitted=[]
                for z in g['seeds']:
                    h=z['history']
                    best=config_proof(h,z['best_epoch'],True)
                    require(all(r['negative_slots'] in tgslots and r['calibrated_at']==tcal and
                                r['selection']['queries']==early_count for r in h),'DyGFormer slots or cutoff')
                    require(z['selection']['mrr']==best['early_mrr'] and z['full_validation']['queries']==len(v.q),'full validation')
                    fitted.append(dict(seed=z['seed'],**best))
                grid.append(dict(config=g['config'],fits=fitted))
            else:
                require(g['selection']['queries']==early_count and g['full_validation']['queries']==len(v.q),'structural selection')
                grid.append(dict(config=g['config'],early_mrr=g['selection']['mrr']))
        sel[method]=dict(grid=grid,selected=dev['selected_index'])
        means=[]; values=[]
        for rf,score in zip(tr['rank_files'],tr['test_results'],strict=True):
            q,r=old.ranks_file(root/rf['path'],rf['sha256'],x.q)
            require(len(q)==score['metrics']['queries']==meta['qt'],'test count')
            inv=1/r
            base_err.append(close(inv.mean(0),score['metrics']['mrr'],1e-12,'baseline MRR'))
            means.append(inv.mean(0).tolist())
            values.append(inv)
        stored[method]=np.stack(values if len(values)==3 else values*3)
        tests[method]=dict(seed_pool_means=means,rank_file_count=len(values),tied_to_lock=True)
    selections[ds]=sel
    fp=dp/'test_metrics_PRIVATE.npz'
    with np.load(fp,allow_pickle=False) as z:
        require(set(z.files)=={'metrics','q','src','arms'},'R10 layout')
        require(np.array_equal(z['q'],x.q) and np.array_equal(z['src'],x.src[x.q]),'R10 query or source')
        arms=z['arms'].tolist()
        require(arms==list(rr.frozen.ARMS) and len(arms)==11 and arms.count('D')==1,'R10 arms')
        m=z['metrics']
        require(m.shape==(3,11,len(x.q),2,6) and np.isfinite(m).all(),'metric shape/finite check')
        D=m[:,arms.index('D'),:,:,0].copy()
        shape=list(m.shape);dtype=str(m.dtype)
        del m
    # Validate membership in the 201 allowable reciprocal ranks; never decode or persist a D rank.
    require(np.isin(D,1.0/(np.arange(2,203,dtype=np.float64)*0.5)).all(),'D reciprocal rank support')
    de=[]; pe=[]; diffs=[]
    for i,pool in enumerate(old.POOLS):
        dm=D[:,:,i].mean(axis=1)
        de.append(close(dm,[orig[ds,pool,s] for s in range(3)],1e-10,'R10 published D'))
        pe.append(close(dm,prior[ds,pool],1e-10,'R13 prior D'))
        for method,b in stored.items():
            row=desc[ds,method,pool]
            bm=b[:,:,i].mean(1)
            diffs.append(close([dm.mean(),bm.mean(),(dm-bm).mean()],
                [float(row[y]) for y in ('D_mean','baseline_mean','D_minus_baseline')],1e-10,'published differences'))
    verify_after(v,args); verify_after(x,args)
    src=x.src[x.q].copy()
    cached[ds]=(src,D,stored)
    validated[ds]=dict(status='PASS',queries=len(x.q),clusters=int(np.unique(src).size),dev_queries=len(v.q),
        train_events=x.train_end,validation_end=x.val_end,total_events=x.end,
        q_order_match=True,src_match=True,seeds=[0,1,2],pools=list(old.POOLS),arms=arms,
        input_sha256=x.hashes,legal_negative_slots_checked=risks,strict_timestamp_boundaries=True,
        metrics_shape=shape,metric_dtype=dtype,metrics_sha256=manifest[ds+'/test_metrics_PRIVATE.npz'],
        reciprocal_support_ok=True,D_seed_pool_means=D.mean(axis=1).tolist(),
        max_abs_error=dict(R10_D=max(de),R13_D=max(pe),baseline=max(base_err),published_summary=max(diffs)),baselines=tests)
    log('COHORT_VALIDATED '+ds)
    del x,v
require(len(cached)==2 and 'torch' not in sys.modules,'admission or CPU isolation')
verify_again()
admission=dict(status='BOTH_DATASETS_PASS',started_utc=started,admitted_utc=now(),datasets=validated,
    bindings=pins,sha256_files_before=len(checked),driver_sha256=sha(__file__),dev_files=38,
    python=sys.version.split()[0],numpy=np.__version__,gpu_devices=0,training=False,inference=False,
    torch_imported=False,private_arrays_exported=False,source_and_release_checks=True)
dump('admission.json',admission)
dump('fairness.json',selections)
log('ALL_GATES_PASSED')
paired=[]
t0=time.monotonic()
for ds,(source,D,stored) in cached.items():
    for method,b in stored.items():
        for i,pool in enumerate(old.POOLS):
            raw=D[:,:,i]-b[:,:,i]
            eff=D[:,:,i]-(.98 if pool=='ordinary' else 1)*b[:,:,i]
            z=dict(dataset=ds,baseline=method,pool=pool,raw_mrr_diff=float(raw.mean()),
                   seed_raw=raw.mean(1).tolist(),effect=float(eff.mean()),seed_effects=eff.mean(1).tolist(),
                   **old.bootstrap(eff,source))
            paired.append(z)
            log('ENDPOINT_COMPUTED '+ds+' '+method+' '+pool)
require(len(paired)==12,'family incomplete')
adjusted=old.holm([z['p_source'] for z in paired])
for z,pv in zip(paired,adjusted,strict=True):
    z['p_holm']=float(pv)
    z['pass']=bool(z['effect']>=(0 if z['pool']=='ordinary' else .005) and min(z['seed_effects'])>0
                   and z['source_ci'][0]>0 and z['cross_ci'][0]>0 and pv<.05)
seconds=time.monotonic()-t0
verify_again()
require(sha(__file__)==admission['driver_sha256'] and 'torch' not in sys.modules,'analysis changed')
dump('paired.json',dict(scope='R13C_POST_HOC_SUPPLEMENT_ONLY',R13_original_paired='BLOCKED',
    R10_unchanged=True,R9_D2='NOT_SUPPORTED',independent_confirmation=False,
    ordinary='D minus 0.98 times baseline (noninferiority)',difficult='D minus baseline (minimum point estimate 0.005)',
    draws=2000,seed_per_endpoint=9831,interval_level=.95,holm_family=12,paired_endpoints=paired,
    passed=sum(z['pass'] for z in paired),admission_sha256=sha('/out/admission.json')))
with P('/out/paired.csv').open('x',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(paired[0]))
    writer.writeheader()
    writer.writerows(paired)
u=resource.getrusage(resource.RUSAGE_SELF)
dump('completion.json',dict(status='COMPLETE',started_utc=started,ended_utc=now(),wall_s=time.monotonic()-start,
    paired_s=seconds,user_cpu_s=u.ru_utime,system_cpu_s=u.ru_stime,peak_rss_kib=u.ru_maxrss,
    sha256_files_verified_after=len(checked),protocol_commit=pins['protocol_commit'],
    original_R13_paired='BLOCKED',scope='POST_HOC',outputs_sha256={p.name:sha(p) for p in sorted(P('/out').iterdir())}))
log('FINAL_CHECKS_PASS')
