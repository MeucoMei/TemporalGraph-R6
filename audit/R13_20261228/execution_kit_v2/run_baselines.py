#!/usr/bin/env python3
"""R13 separate comparison workflow. Dev -> lock -> test. Original R10 is read-only.
Only run on the actual experiment host after the frozen-input and upstream checks pass.
"""
import argparse, json, sys, time, traceback
from pathlib import Path
import numpy as np
from r13_common import (R10,UPSTREAM,need,check,sha,read,save,newdir,source_fingerprints,bind_r10,add_common,verify_repo,aggregate,verify_after)
from structural import fit_structure,replay,PPR_GRID,BASE3_GRID
from dygformer import fit_dy,test_dy,pilot_dy,GRID

METHODS=('ppr','base3','dygformer')
REFERENCE_COMMIT='ebeb93672f29a6f3c3577961a82da9cf8c267d04'

def dev_receipt_path(dev_root,ds,method):return Path(dev_root)/ds/method/'receipt.json'
def expected_grid(method):return PPR_GRID if method=='ppr' else BASE3_GRID if method=='base3' else GRID

def verify_dev_receipt(p,ds,method):
    r=read(p);need(r['status']=='DEVELOPMENT_COMPLETE' and r['dataset']==ds and r['method']==method,'Incomplete or wrong development receipt')
    need(r['source_hashes']==source_fingerprints() and r['selection_uses_test'] is False and r['test_arrays_opened'] is False,'Changed runner or test-informed selection')
    need(r['upstream_commit']==UPSTREAM.get(method),'Upstream identity mismatch')
    need(r['input_hashes']=={k:v for k,v in R10[ds].items() if k.startswith('dev/')},'Development input mismatch')
    need([a['config'] for a in r['grid']]==expected_grid(method),'Grid changed or incomplete')
    index=r['selected_index'];need(r['selected']==expected_grid(method)[index],'Selected configuration mismatch')
    # Recompute the selection from all completed development arms.
    if method=='dygformer':
        for row in r['grid']:
            need([z['seed'] for z in row['seeds']]==[0,1,2],'Missing modern-model seed')
            for z in row['seeds']:
                need(z['history'] and all(e['positives']==R10[ds]['n'] for e in z['history']),'Incomplete training prefix')
                check(p.parent/z['checkpoint'],z['sha256'])
        v=[np.mean([s['selection']['mrr'] for s in row['seeds']],axis=0) for row in r['grid']]
        need([z['seed'] for z in r['checkpoint_files']]==[0,1,2],'Missing locked checkpoints')
        for z in r['checkpoint_files']:check(p.parent/z['path'],z['sha256'])
    else:
        need(all(row['cost']['full_replay'] and row['cost']['queries']==R10[ds]['qv'] for row in r['grid']),'Pilot used as selection')
        v=[row['selection']['mrr'] for row in r['grid']]
        check(p.parent/'validation_ranks.npz',r['validation_ranks_sha256'])
    pick=max(range(len(v)),key=lambda i:(v[i][1],v[i][0],-i));need(index==pick,'Selection differs from frozen validation rule')
    return r

def create_lock(a):
    # Write one independent release only after the complete 2 x 3 development family.
    out=Path(a.out).resolve();need(not out.exists(),'Release already exists; refusing overwrite')
    dev=Path(a.dev_root).resolve();test=Path(a.test_root).resolve();need(not test.exists(),'Test root already exists')
    need(test!=dev and dev not in test.parents and test not in dev.parents,'Test and development roots must be separate')
    entries={}
    for ds in R10:
        for method in METHODS:
            p=dev_receipt_path(dev,ds,method);r=verify_dev_receipt(p,ds,method)
            entries[f'{ds}/{method}']={'receipt':str(p),'receipt_sha256':sha(p),'selected':r['selected'],'test_out':str(test/ds/method)}
    save(out,{'status':'R13_BASELINE_TEST_RELEASED','reference_commit':REFERENCE_COMMIT,'source_hashes':source_fingerprints(),'selection_uses_test':False,'test_design_after_r10_results':True,'entries':entries,'test_root':str(test)});print('R13 independent test release:',out,sha(out),flush=True)

def test_release(a):
    release=read(a.release);need(release['status']=='R13_BASELINE_TEST_RELEASED' and release['source_hashes']==source_fingerprints(),'Invalid or stale R13 release')
    need(release['reference_commit']==REFERENCE_COMMIT and release['selection_uses_test'] is False,'Release identity mismatch')
    need(set(release['entries'])=={f'{d}/{m}' for d in R10 for m in METHODS},'Incomplete release family')
    for key,e in release['entries'].items():
        check(e['receipt'],e['receipt_sha256']);ds,method=key.split('/');r=verify_dev_receipt(Path(e['receipt']),ds,method);need(r['selected']==e['selected'],'Changed locked selection')
    e=release['entries'][f'{a.dataset}/{a.method}'];need(Path(a.out).resolve()==Path(e['test_out']).resolve(),'Test output is not the single designated path')
    p=Path(e['receipt']);return p.parent,read(p),sha(a.release)

def pilot(a,x,out):
    if a.method=='dygformer':
        need(a.dygformer_repo is not None and a.r6_scripts is not None,'Need pinned DyGLib and R6 scripts');r=pilot_dy(x,a.dygformer_repo,a.r6_scripts)
    else:
        rows=[]
        for cfg in expected_grid(a.method):
            ranks,auc,cost=replay(x,a.method,cfg,a.base3_repo,stop_after_queries=64);rows.append({'config':cfg,'sample_metrics':aggregate(ranks,auc),'cost':cost})
        r={'status':'PILOT_ONLY','config_pilots':rows}
    return r

def run(a):
    if a.method=='base3':need(a.base3_repo is not None,'Missing Base3 checkout');verify_repo(a.base3_repo,'base3')
    if a.method=='dygformer':need(a.dygformer_repo is not None and a.r6_scripts is not None,'Missing DyGLib or repaired R6 source');verify_repo(a.dygformer_repo,'dygformer')
    # Admission and pilot do not open any sealed test file. Dev must be run with a dev-only mount.
    dev=receipt=release_hash=None
    if a.action=='test':
        need(a.release is not None,'A fresh R13 release is mandatory');dev,receipt,release_hash=test_release(a)
    out=newdir(a.out,[a.inputs,a.frozen,a.runner,a.reference]+[x for x in (a.r6_scripts,a.base3_repo,a.dygformer_repo) if x is not None]);beg=time.perf_counter()
    claim={'action':a.action,'dataset':a.dataset,'method':a.method,'source_hashes':source_fingerprints(),'release_sha256':release_hash,'original_r10_modified':False};save(out/'claim.json',claim)
    try:
        x=bind_r10(a,a.dataset,'sealed_test' if a.action=='test' else 'dev')
        if a.action=='admit':
            r={'status':'INPUT_ADMITTED_DEV_ONLY','events':len(x.ts),'queries':len(x.q),'candidate_shape':list(x.cand.shape)}
        elif a.action=='pilot':r=pilot(a,x,out)
        elif a.action=='dev':
            need(a.pilot_receipt is not None,'Require a separate dev-only pilot receipt')
            pr=read(a.pilot_receipt);need(pr['status']=='PILOT_ONLY' and pr['dataset']==a.dataset and pr['method']==a.method and pr['source_hashes']==source_fingerprints(),'Pilot identity mismatch');need(pr['input_hashes']==x.hashes and pr['test_arrays_opened'] is False,'Pilot input or isolation mismatch');need([z['config'] for z in pr['config_pilots']]==expected_grid(a.method),'Not all configuration pilots passed')
            if a.method=='dygformer':r=fit_dy(x,a.dygformer_repo,a.r6_scripts,out)
            else:r=fit_structure(x,a.method,a.base3_repo,out);r['validation_ranks_sha256']=sha(out/'validation_ranks.npz')
            r.update(status='DEVELOPMENT_COMPLETE',pilot_receipt_sha256=sha(a.pilot_receipt))
        else:
            if a.method=='dygformer':rows=test_dy(x,a.dygformer_repo,a.r6_scripts,dev,receipt,out)
            else:
                ranks,auc,cost=replay(x,a.method,receipt['selected'],a.base3_repo);np.savez_compressed(out/'deterministic_ranks.npz',event_index=x.q,ranks=ranks,auc=auc);rows=[{'seed':None,'metrics':aggregate(ranks,auc),'cost':cost}]
            r={'status':'LOCKED_TEST_COMPLETE','selected':receipt['selected'],'test_results':rows,'rank_files':[{ 'path':p.name,'sha256':sha(p)} for p in sorted(out.glob('*_ranks.npz'))]}
        verify_after(x,a)
        r.update(claim,input_hashes=x.hashes,upstream_commit=UPSTREAM.get(a.method),selection_uses_test=False,test_arrays_opened=a.action=='test',seconds=time.perf_counter()-beg,scope='POST_R10_EXTENDED_COMPARISON_NOT_NEW_INDEPENDENT_CONFIRMATION')
        save(out/'receipt.json',r);print(json.dumps(r,ensure_ascii=False,allow_nan=False),flush=True)
    except BaseException as ex:
        save(out/'failure.json',{**claim,'status':'STOPPED','error':str(ex),'traceback':traceback.format_exc(),'seconds':time.perf_counter()-beg});raise

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    for act in ('admit','pilot','dev','test'):
        q=sub.add_parser(act);add_common(q);q.add_argument('--method',choices=METHODS,required=True);q.add_argument('--base3-repo',type=Path);q.add_argument('--dygformer-repo',type=Path);q.add_argument('--r6-scripts',type=Path);q.add_argument('--pilot-receipt',type=Path);q.add_argument('--release',type=Path)
    q=sub.add_parser('lock');q.add_argument('--dev-root',type=Path,required=True);q.add_argument('--test-root',type=Path,required=True);q.add_argument('--out',type=Path,required=True)
    a=p.parse_args();create_lock(a) if a.action=='lock' else run(a)
if __name__=='__main__':main()
