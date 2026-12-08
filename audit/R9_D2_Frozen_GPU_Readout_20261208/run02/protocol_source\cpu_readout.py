#!/usr/bin/env python3
"""R9-D2 CPU stage: import unchanged original readout, never execute TGN."""
import os
os.environ['CUDA_VISIBLE_DEVICES']='-1';os.environ['NVIDIA_VISIBLE_DEVICES']='void'
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='2'
import argparse,platform,sys
from common import *

def load_original(strict=True):
    verify_pins(ROOT/'source',SOURCE_PINS)
    import torch
    require(torch.cuda.device_count()==0 and not torch.cuda.is_available(),'GPU visible in CPU stage')
    import pandas,scipy
    sys.path.insert(0,str(ROOT/'source'));import readout as ro
    os.environ['CUDA_VISIBLE_DEVICES']='-1'
    require(torch.cuda.device_count()==0 and not torch.cuda.is_available(),'CPU isolation failed')
    env={'python':platform.python_version(),'torch':str(torch.__version__),'numpy':np.__version__,'pandas':pandas.__version__,'scipy':scipy.__version__,'cuda_devices':torch.cuda.device_count()}
    if strict:
        require(os.environ.get('R9D2_IMAGE_PIN')==IMAGE and sys.platform.startswith('linux') and env['torch']=='2.6.0+cu124' and env['numpy']=='1.26.4' and env['pandas']=='2.2.3' and env['scipy']=='1.17.1','CPU runtime or dependency mismatch')
    return ro,env

def sealed(root,gh):
    s=read(root/'gpu_release.json');require(s['status']=='ALL_SIX_VALIDATION_EXPORTS_VERIFIED' and s['r9_gate_sha256']==gh and s['exports']==all_exports(root,gh),'GPU export seal mismatch')
    return sha(root/'gpu_release.json')

def fit_one(a,ro,gh,release):
    src=export_paths(a.out,a.dataset,a.seed);v=read(src/'export_receipt.json')
    data,q,cand=ro.load_data(a.root,a.dataset);ids,X=ro.features(data,q,cand)
    with np.load(src/'validation_logits_PRIVATE.npz',allow_pickle=False) as arr:
        require(np.array_equal(arr['event_index'],q),'Logit query identity mismatch');z=arr['logits'].copy()
    require(z.shape==ids.shape and z.dtype==np.float32 and np.isfinite(z).all(),'Invalid private logit array')
    # Recompute parity from the private logits and hash-bound original ranks on CPU.
    require(sha(a.old_ranks)==v['bindings']['original_validation_rank_sha256'],'Old rank binding mismatch')
    with np.load(a.old_ranks,allow_pickle=False) as f:
        require(np.array_equal(f['event_index'],q),'Old rank query identity mismatch');old=f['ranks'].copy()
    pr=parity(z,old);require(pr['passed'],'CPU array parity failed');prior=read(src/'parity.json')
    require(pr['exact_rank_fraction']==prior['exact_rank_fraction'] and pr['mrr_absolute_error']==prior['mrr_absolute_error'],'Parity discrepancy across stages')
    out=a.out/'readout'/a.dataset/f'seed{a.seed}';out.mkdir(parents=True,exist_ok=False)
    # Retain original readout.py computational path, feature ordering, time split and optimizer.
    _,raw=ro.score_metrics(z);qt=data.ts[q];cutoff=qt[len(q)//2];early=qt<cutoff;late=~early
    require(early.sum()>=100 and late.sum()>=100,'Chronological split too small')
    F=np.concatenate((z[...,None],X),axis=-1);metrics=[raw[late]];fits={}
    for name,n in [('B',7),('D',8)]:
        b,fr=ro.fit_readout(F[early,0,:,:n]);fits[name]=fr
        ro.save(out/f'{name}_fit.json',fr);require(fr['converged'],name+' failed to converge')
        zz=np.einsum('qpkf,f->qpk',F[late,:,:,:n].astype(float),b,optimize=True);metrics.append(ro.score_metrics(zz)[1])
    with (out/'late_metrics.npz').open('xb') as stream:np.savez_compressed(stream,event_index=q[late],source=data.src[q[late]],metrics=np.stack(metrics),arms=np.array(['A','B','D']))
    # Original ro.analyze expects the receipt fields below. gpu_used refers only to CPU fitting.
    ro.save(out/'cpu_parity.json',pr)
    ro.save(out/'receipt.json',{'status':'COMPLETE','dataset':a.dataset,'seed':a.seed,'r9_summary_sha256':gh,'early_queries':int(early.sum()),'late_queries':int(late.sum()),'cutoff':float(cutoff),'test_scores_read':False,'gpu_used':False,'neural_fit':False,'upstream_gpu_inference':True,'gpu_release_sha256':release,'export_receipt_sha256':sha(src/'export_receipt.json'),'metrics_sha256':sha(out/'late_metrics.npz'),'parity_sha256':sha(out/'cpu_parity.json'),'fit_sha256':{k:sha(out/f'{k}_fit.json') for k in fits}})
    print(a.dataset,a.seed,'CPU_READOUT_COMPLETE',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['selftest','preflight','seal','fit','analyze']);p.add_argument('--r9-results',type=Path);p.add_argument('--out',type=Path);p.add_argument('--root',type=Path);p.add_argument('--old-ranks',type=Path);p.add_argument('--dataset',choices=DATASETS);p.add_argument('--seed',type=int,choices=range(3));a=p.parse_args()
    ro,env=load_original(a.action!='selftest')
    if a.action=='selftest':ro.selftest();return
    require(a.r9_results is not None and a.out is not None,'Missing inputs');gh=gate(a.r9_results);require(ro.gate(a.r9_results)==gh,'Original R9 gate mismatch')
    if a.action=='preflight':save(a.out/'cpu_environment.json',env);ro.selftest();return
    if a.action=='seal':save(a.out/'gpu_release.json',{'status':'ALL_SIX_VALIDATION_EXPORTS_VERIFIED','r9_gate_sha256':gh,'exports':all_exports(a.out,gh)});return
    release=sealed(a.out,gh)
    if a.action=='fit':require(all(getattr(a,k) is not None for k in ('dataset','seed','root','old_ranks')),'Incomplete fit args');fit_one(a,ro,gh,release);return
    for ds,seed in ORDER:
        r=read(a.out/'readout'/ds/f'seed{seed}'/'receipt.json');require(r['gpu_release_sha256']==release and r['export_receipt_sha256']==sha(export_paths(a.out,ds,seed)/'export_receipt.json') and r['upstream_gpu_inference'] is True,'CPU receipt release binding mismatch')
    ro.analyze(a.out/'readout',gh)
if __name__=='__main__':main()
