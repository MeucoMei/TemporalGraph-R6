#!/usr/bin/env python3
"""Only frozen R6 validation inference on one authorized GPU; no optimizer/fit/test."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='2'
import argparse,sys,time,platform
import torch
from common import *

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('r9-results','root','r6-scripts','backbone','old-runs','old-lock','out'):p.add_argument('--'+x,type=Path,required=True)
    p.add_argument('--dataset',choices=DATASETS,required=True);p.add_argument('--seed',type=int,choices=range(3),required=True)
    a=p.parse_args();gh=gate(a.r9_results)
    require(os.environ.get('R9D2_IMAGE_PIN')==IMAGE and sys.platform.startswith('linux') and str(torch.__version__)=='2.6.0+cu124' and torch.version.cuda=='12.4' and np.__version__=='1.26.4','Original runtime mismatch')
    require(torch.cuda.device_count()==1 and torch.cuda.is_available(),'One authorized GPU required')
    dev=torch.device('cuda:0');require('RTX 3090' in torch.cuda.get_device_name(dev),'Original GPU class required')
    torch.set_num_threads(2);torch.set_num_interop_threads(1)
    verify_pins(a.r6_scripts,ENGINE);sys.path.insert(0,str(a.r6_scripts))
    import r6_wiki_control_train as eng
    import r6_wiki_control_samplers as sam
    require(Path(eng.__file__).resolve()==(a.r6_scripts/'r6_wiki_control_train.py').resolve(),'Wrong engine')
    f,r,bind=bind_old(a,eng);data,q,cand=load_data(a.root,a.dataset)
    out=export_paths(a.out,a.dataset,a.seed);out.mkdir(parents=True,exist_ok=False)
    save(out/'environment.json',{'python':platform.python_version(),'torch':str(torch.__version__),'numpy':np.__version__,'cuda_build':torch.version.cuda,'gpu':torch.cuda.get_device_name(dev),'visible_devices':torch.cuda.device_count(),'image_pin':IMAGE,'allow_tf32_matmul':torch.backends.cuda.matmul.allow_tf32,'allow_tf32_cudnn':torch.backends.cudnn.allow_tf32,'deterministic_algorithms':torch.are_deterministic_algorithms_enabled()})
    graph=sam.StrictNeighbors(data);TGN=eng.reference(a.backbone)
    model=TGN(graph,data.node,data.edge,dev,n_layers=1,n_heads=2,dropout=.1,use_memory=True,message_function='identity',memory_dimension=data.node.shape[1],n_neighbors=10).to(dev)
    best=torch.load(f/'best.pt',map_location=dev,weights_only=True);require(best['identity']==r['identity'],'Checkpoint identity mismatch')
    model.load_state_dict(best['model']);model.memory.restore_memory(best['train_end_memory']);model.eval()
    ids=np.concatenate((data.dst[q,None,None].repeat(2,axis=1),cand),axis=2);z=np.full(ids.shape,np.nan,np.float32);qt=data.ts[q];beg=time.perf_counter()
    # Same no_grad, batching, logit function and real-event memory commits as original R6.
    with torch.no_grad():
        for sl in eng.ranges(data.ts,data.train_end,data.val_end,eng.CONFIG['batch']):
            i=int(np.searchsorted(qt,data.ts[sl.start],side='left'));j=int(np.searchsorted(qt,data.ts[sl.stop-1],side='right'))
            if j>i:
                sub=q[i:j];width=202;mem=eng.snapshot(model)
                z[i:j]=eng.logits(model,graph,mem,np.repeat(data.src[sub],width),ids[i:j].reshape(-1),np.repeat(data.ts[sub],width),False).reshape(j-i,2,101).cpu().numpy()
            eng.commit(model,data.src[sl],data.dst[sl],data.ts[sl],np.arange(sl.start+1,sl.stop+1))
    torch.cuda.synchronize(dev);elapsed=time.perf_counter()-beg
    with np.load(f/'validation_ranks.npz',allow_pickle=False) as old:
        require(np.array_equal(old['event_index'],q),'Old query identity mismatch');ranks=old['ranks'].copy()
    report=parity(z,ranks);report.update({'seconds':elapsed,'test_scores_read':False,'neural_fit':False,'bindings':bind});save(out/'parity.json',report)
    require(report['passed'],'Frozen GPU rank parity failed; TECHNICAL_STOP (no retries)')
    with (out/'validation_logits_PRIVATE.npz').open('xb') as fh:np.savez_compressed(fh,event_index=q,logits=z)
    save(out/'export_receipt.json',{'status':'VALIDATION_LOGITS_SEALED','dataset':a.dataset,'seed':a.seed,'r9_gate_sha256':gh,'bindings':bind,'gpu_inference_only':True,'neural_fit':False,'test_scores_read':False,'logits_sha256':sha(out/'validation_logits_PRIVATE.npz'),'parity_sha256':sha(out/'parity.json'),'environment_sha256':sha(out/'environment.json')})
    print(a.dataset,a.seed,'VALIDATION_LOGITS_SEALED',report,flush=True)
if __name__=='__main__':main()
