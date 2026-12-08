"""R9-D CPU-only score calibration. No model training; no test input."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='2'
os.environ['CUDA_VISIBLE_DEVICES']=''
import argparse, hashlib, json, time, sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
from diagnose import PINS, History, feat, sha
from analyze import bootstrap

LOCKS={'Wikipedia':'2d7817608f8c9578097f1f75e1c79241c3e09460a0f19260326b35dcb788f542','LastFM':'69975c8ba13090619672e708c7ae4f2b2bb1e1168a3c2df5e944df3787b67606'}
ENGINE={'r6_wiki_control_train.py':'46636ae6cc3fe6eae5b23517bd152440d6df5caee29740b1f6215641dedd6be5','r6_wiki_control_samplers.py':'1d62d11c00e6df99d7037eee35a38e511911d58d8c59787220ae6e0c615641e2','r6_wiki_control_contract.py':'4e642d759e0fc122f29fbe751a8ce8ccdd37d4293cb0a12ef9caef0591606430','verify_r6_candidates.py':'9499747f6064b5a1c40d6488d596f8e52be5feb269a3f2022fa1346380aead45','r6_tgn_reference_SHA256.txt':'5fc904e1a71687045b44b2b7028ce96b5b271f87346b63535653b940efc9544a'}
FEATURE_PINS={'Wikipedia':('cb36f4746e148e63a5754152046f40f7deb256143cd1a0058e26f799f71962e1','e44f2ee337c69ab3e00ea7e0f73b6343ac69d202d2ca3def097989559eee006d'),'LastFM':('99e06b93e08bc8cbc723aa37d511f75e4f9c2d8b38747e28b04b5c9a7718b64a','b768cf09733a244e1474fc6f08334cc3374e40cbdc18f4464e1e2c3c21259a01')}
BACKBONE='d55bbe678acabb9fc3879c408fd1f2e15919667c'

def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def save(p,obj):
    p=Path(p)
    with p.open('x',encoding='utf8') as f:json.dump(obj,f,indent=2,allow_nan=False);f.write('\n')
def gate(root):
    s=read(root/'summary.json');require(set(s['completed_datasets'])=={'Wikipedia','LastFM','Reddit'} and s['core_holm_family']==24 and not s['lastfm_pending'],'Complete original R9 first')
    g={r['dataset']:r['diagnostic_pass'] for r in s['diagnostic_gates'] if r['contrast']=='CT-C'}
    require(g.get('Wikipedia') and g.get('LastFM'),'R9-D stopped: R9 two-dataset gate not supported')
    for ds in ('Wikipedia','LastFM','Reddit'):
        r=read(root/ds/'execution.json');require(r['fits']==r['converged']==21 and not r['gpu_used'] and not r['test_scores_read'],'R9 incomplete or nonconverged')
    a=read(root/'LastFM'/'input_audit.json');require(a['sha256']==PINS['LastFM'][0] and a['r6_validation_sha256']==PINS['LastFM'][1] and a['split_counts']==PINS['LastFM'][2] and not a['test_scores_read'] and a['test_rows_processed']==0,'LastFM provenance mismatch')
    return sha(root/'summary.json')

def load_data(root,ds):
    eh,vh,split=PINS[ds];folder=root/'protocol/r6_candidates'/ds;p=folder/'all_positive_events.npz';v=folder/'validation_candidates.npz'
    require(sha(p)==eh and sha(v)==vh,'Frozen R6 event/validation candidate hash mismatch')
    train_end,val_end=np.cumsum(split)[:2]
    with np.load(p,allow_pickle=False) as f:
        require(np.array_equal(f['split'],np.repeat(np.arange(3),split)),'Split mismatch')
        src,dst,ts=[f[k][:val_end].copy() for k in ('src','dst','timestamp')]
    require(np.all(np.diff(ts)>=0) and ts[train_end-1]<ts[train_end],'Bad chronological split')
    with np.load(v,allow_pickle=False) as f:
        q=f['event_index'].copy();cand=np.stack((f['ordinary'],f['difficult']),axis=1)
        for k,x in [('src',src),('dst',dst),('timestamp',ts)]:require(np.array_equal(x[q],f[k]),'Candidate identity mismatch')
    require(len(q)==(1345 if ds=='Wikipedia' else 19648) and len(np.unique(q))==len(q) and np.all(np.diff(ts[q])>=0) and np.all(q>=train_end) and np.all(q<val_end) and cand.shape==(len(q),2,100),'Validation queries invalid')
    base=root/'data'/ds.lower();ep=base/f'ml_{ds.lower()}.npy';npth=base/f'ml_{ds.lower()}_node.npy'
    require((sha(ep),sha(npth))==FEATURE_PINS[ds],'Feature hash mismatch')
    edge=np.load(ep,mmap_mode='r',allow_pickle=False);node=np.load(npth,mmap_mode='r',allow_pickle=False)
    require(edge.shape[0]==sum(split)+1 and len(node)>max(src.max(),dst.max()),'Feature identity mismatch')
    # Full node table is needed for the checkpoint shape; adjacency and event replay end at validation.
    return SimpleNamespace(src=src,dst=dst,ts=ts,train_end=int(train_end),val_end=int(val_end),node=node,edge=edge),q,cand

def features(data,q,cand):
    H=History(data.src,data.dst,data.ts);require(np.isin(q,H.q).all(),'Not first-link evaluation queries')
    ids=np.concatenate((data.dst[q,None,None].repeat(2,axis=1),cand),axis=2)
    X=np.empty((len(q),2,101,7),np.float32);seen=0
    for k,u,w,now,allowed,dc,dd,dm,sd,sm,first in H.replay(q):
        require(k==q[seen] and np.isin(cand[seen],allowed).all(),'Illegal validation candidate')
        require(all(len(np.unique(cand[seen,j]))==100 for j in range(2)),'Duplicate negatives')
        X[seen]=feat(now,ids[seen].ravel(),dc,dd,dm,sd,sm,first).reshape(2,101,-1)[:,:,[0,1,2,3,10,11,4]];seen+=1
    require(seen==len(q) and np.isfinite(X).all(),'Feature replay incomplete');return ids,X

def score_metrics(z):
    delta=z[...,0,None]-z[...,1:];rank=1+(delta<0).sum(-1)+.5*(delta==0).sum(-1)
    auc=(delta>0).mean(-1)+.5*(delta==0).mean(-1)
    return rank,np.stack((1/rank,auc,logsumexp(z,axis=-1)-z[...,0]),axis=-1)

def fit_readout(X):
    # X: n_queries x 101 x p, with first feature the frozen TGN logit.
    Z=X.astype(np.float64);Z-=Z.mean(axis=1,keepdims=True);n,k,p=Z.shape
    scale=np.maximum(Z.reshape(-1,p).std(0),1e-6);Z/=scale
    flat=np.ascontiguousarray(Z.reshape(-1,p));pos=Z[:,0].mean(0)
    def obj(b):
        z=(flat@b).reshape(n,k);ls=logsumexp(z,axis=1);pr=np.exp(z-ls[:,None]);return (ls-z[:,0]).mean()+.0005*np.dot(b,b),flat.T@pr.ravel()/n-pos+.001*b
    init=np.zeros(p);init[0]=1
    r=minimize(obj,init,jac=True,method='L-BFGS-B',bounds=[(1e-6,None)]+[(None,None)]*(p-1),options={'maxiter':150,'ftol':1e-10,'gtol':1e-6})
    receipt={'converged':bool(r.success),'iterations':int(r.nit),'objective':float(r.fun),'coefficients':(r.x/scale).tolist(),'message':str(r.message)}
    return r.x/scale,receipt

def extract(a):
    import torch
    torch.set_num_threads(a.threads);torch.set_num_interop_threads(1)
    sys.path.insert(0,str(a.r6_scripts))
    for file,h in ENGINE.items():require(sha(a.r6_scripts/file)==h,'Engine hash mismatch: '+file)
    import r6_wiki_control_train as eng
    import r6_wiki_control_samplers as sam
    require(Path(eng.__file__).resolve()==(a.r6_scripts/'r6_wiki_control_train.py').resolve(),'Wrong engine loaded')
    require(sha(a.old_lock)==LOCKS[a.dataset],'Old lock hash mismatch')
    lock=read(a.old_lock);require(lock['status']=='REVIEWED_VALIDATION_LOCK' and lock['scope']==a.dataset,'Wrong original lock')
    if a.dataset=='Wikipedia':
        # Original Wikipedia lock binds the validation-only gate receipt, not a direct flag.
        gp=a.old_runs/'frozen_gate_diagnosis.json';require(sha(gp)==lock['gate_receipt_sha256'] and read(gp)['selection_uses_test'] is False,'Old Wikipedia gate mismatch')
    else:require(lock['selection_uses_test'] is False,'Old LastFM lock not validation-only')
    f=a.old_runs/'fixed_50pct'/f'seed{a.seed}';r=read(f/'fit_receipt.json');binding=lock['methods']['fixed_50pct'][str(a.seed)]
    require(binding['source_method']=='fixed_50pct' and binding['formal_fit_verified'],'Wrong old arm')
    for name,path in [('checkpoint_sha256','best.pt'),('fit_receipt_sha256','fit_receipt.json')]:
        require(sha(f/path)==binding[name],f'Old lock {name} mismatch')
    # Wikipedia binds the rank through the sealed fit receipt; LastFM binds both.
    require(r['checkpoint_sha256']==binding['checkpoint_sha256'] and sha(f/'validation_ranks.npz')==r['validation_rank_sha256'] and binding.get('validation_rank_sha256',r['validation_rank_sha256'])==r['validation_rank_sha256'],'Old validation rank mismatch')
    require(r['status']=='FIT_AND_VALIDATION_COMPLETE' and r['identity']['method']=='fixed_50pct' and r['identity']['seed']==a.seed and r['identity']['backbone']==BACKBONE and r['identity']['config']==eng.CONFIG,'Wrong fitted model')
    data,q,cand=load_data(a.root,a.dataset);ids,X=features(data,q,cand)
    g=sam.StrictNeighbors(data);TGN=eng.reference(a.backbone);dev=torch.device('cpu');torch.manual_seed(a.seed)
    model=TGN(g,data.node,data.edge,dev,n_layers=1,n_heads=2,dropout=.1,use_memory=True,message_function='identity',memory_dimension=data.node.shape[1],n_neighbors=10).to(dev)
    best=torch.load(f/'best.pt',map_location=dev,weights_only=True);require(best['identity']==r['identity'],'Checkpoint identity mismatch');model.load_state_dict(best['model']);model.memory.restore_memory(best['train_end_memory']);model.eval()
    scores=np.empty(ids.shape,np.float32);scores.fill(np.nan);qt=data.ts[q];beg=time.perf_counter()
    with torch.no_grad():
        for sl in eng.ranges(data.ts,data.train_end,data.val_end,eng.CONFIG['batch']):
            i,j=np.searchsorted(qt,[data.ts[sl.start],data.ts[sl.stop-1]],side='left');j=int(np.searchsorted(qt,data.ts[sl.stop-1],side='right'));i=int(i)
            if j>i:
                sub=q[i:j];width=202;mem=eng.snapshot(model)
                scr=eng.logits(model,g,mem,np.repeat(data.src[sub],width),ids[i:j].reshape(-1),np.repeat(data.ts[sub],width),False).reshape(j-i,2,101).cpu().numpy();scores[i:j]=scr
            eng.commit(model,data.src[sl],data.dst[sl],data.ts[sl],np.arange(sl.start+1,sl.stop+1))
    require(np.isfinite(scores).all(),'Incomplete frozen replay')
    rank,raw=score_metrics(scores)
    with np.load(f/'validation_ranks.npz',allow_pickle=False) as old:
        require(np.array_equal(old['event_index'],q),'Original rank query mismatch');oldrank=old['ranks'].copy()
    require(oldrank.shape==rank.shape,'Original rank shape mismatch')
    parity=(rank==oldrank).mean(0);error=np.abs((1/rank).mean(0)-(1/oldrank.astype(float)).mean(0))
    save(a.out/'cpu_parity.json',{'exact_rank_fraction':parity.tolist(),'mrr_absolute_error':error.tolist(),'seconds':time.perf_counter()-beg,'old_lock_sha256':sha(a.old_lock),'checkpoint_sha256':sha(f/'best.pt'),'original_validation_rank_sha256':sha(f/'validation_ranks.npz')})
    require(np.all(parity>=.999) and np.all(error<=.0001),'CPU vs frozen GPU rank parity failed; technical stop')
    # Fit only ordinary candidates in early validation. Same late split across seeds.
    cutoff=qt[len(q)//2];early=qt<cutoff;late=~early
    require(early.sum()>=100 and late.sum()>=100,'Chronological split too small')
    F=np.concatenate((scores[...,None],X),axis=-1);metrics=[raw[late]];fits={}
    for name,n in [('B',7),('D',8)]:
        b,fr=fit_readout(F[early,0,:,:n]);fits[name]=fr
        save(a.out/f'{name}_fit.json',fr);require(fr['converged'],name+' failed to converge')
        z=np.einsum('qpkf,f->qpk',F[late,:,:,:n].astype(float),b,optimize=True);metrics.append(score_metrics(z)[1])
    with (a.out/'late_metrics.npz').open('xb') as stream:np.savez_compressed(stream,event_index=q[late],source=data.src[q[late]],metrics=np.stack(metrics),arms=np.array(['A','B','D']))
    save(a.out/'receipt.json',{'status':'COMPLETE','dataset':a.dataset,'seed':a.seed,'r9_summary_sha256':a.r9_gate_sha,'early_queries':int(early.sum()),'late_queries':int(late.sum()),'cutoff':float(cutoff),'test_scores_read':False,'gpu_used':False,'neural_fit':False,'metrics_sha256':sha(a.out/'late_metrics.npz'),'parity_sha256':sha(a.out/'cpu_parity.json'),'fit_sha256':{k:sha(a.out/f'{k}_fit.json') for k in fits}})
    print(a.dataset,a.seed,'COMPLETE',flush=True)

def analyze(root,gate_hash):
    rng=np.random.default_rng(9831);rows=[];means=[];describe=[]
    for ds in ('Wikipedia','LastFM'):
        vals=[];q0=None;src0=None
        for seed in range(3):
            p=root/ds/f'seed{seed}';r=read(p/'receipt.json');require(r['status']=='COMPLETE' and r['dataset']==ds and r['seed']==seed and r['r9_summary_sha256']==gate_hash and not r['gpu_used'] and not r['test_scores_read'] and not r['neural_fit'] and sha(p/'late_metrics.npz')==r['metrics_sha256'] and sha(p/'cpu_parity.json')==r['parity_sha256'] and all(sha(p/f'{k}_fit.json')==h for k,h in r['fit_sha256'].items()),'Receipt mismatch')
            with np.load(p/'late_metrics.npz',allow_pickle=False) as z:
                q,src,m=z['event_index'],z['source'],z['metrics'];require(z['arms'].tolist()==['A','B','D'] and m.shape==(3,len(q),2,3) and np.isfinite(m).all(),'Metrics mismatch')
                if q0 is None:q0=q.copy();src0=src.copy()
                require(np.array_equal(q0,q) and np.array_equal(src0,src),'Unpaired validation queries');vals.append(m)
        m=np.stack(vals)
        for i,arm in enumerate(['A','B','D']):
            for j,pool in enumerate(['ordinary','difficult']):
                vv=m[:,i,:,j,:];means.append({'dataset':ds,'arm':arm,'pool':pool,'mrr':float(vv[...,0].mean()),'auc':float(vv[...,1].mean()),'nll':float(vv[...,2].mean()),'seed_mrr':vv[...,0].mean(1).tolist()})
        for k,l in [(2,1),(2,0),(1,0)]:
            name=['A','B','D'][k]+'-'+['A','B','D'][l]
            for j,pool in enumerate(['ordinary','difficult']):
                raw=m[:,k,:,j,0]-m[:,l,:,j,0];describe.append({'dataset':ds,'contrast':name,'pool':pool,'mrr_gain':float(raw.mean())})
                if k!=2:continue
                d=m[:,k,:,j,0]-(.98 if j==0 else 1)*m[:,l,:,j,0];sc,cr,p,n=bootstrap(d,src0,rng);seed=d.mean(1)
                rows.append({'dataset':ds,'contrast':name,'endpoint':'ordinary_margin_2pct' if j==0 else 'difficult','effect':float(d.mean()),'seed_effects':seed.tolist(),'positive_seeds':int((seed>0).sum()),'source_ci':sc.tolist(),'cross_ci':cr.tolist(),'p_source':float(p),'source_clusters':int(n)})
    adj=0.
    for i,row in enumerate(sorted(rows,key=lambda r:r['p_source'])):
        adj=min(1.,max(adj,(len(rows)-i)*row['p_source']));row['p_holm']=adj
        row['pass']=bool(row['effect']>=(.005 if row['endpoint']=='difficult' else 0) and row['positive_seeds']==3 and row['source_ci'][0]>0 and row['cross_ci'][0]>0 and adj<.05)
    require(len(rows)==8,'Missing endpoint');save(root/'joint.json',{'status':'DEVELOPMENT_SUPPORT' if all(x['pass'] for x in rows) else 'NOT_SUPPORTED','supported':sum(x['pass'] for x in rows),'endpoint_count':8,'contrasts':rows,'metrics':means,'raw_differences':describe,'independent_confirmation':False,'r9_summary_sha256':gate_hash})
    pd.DataFrame(rows).to_csv(root/'contrasts.csv',index=False);pd.DataFrame(means).to_csv(root/'metrics.csv',index=False)

def selftest():
    # Deterministic synthetic candidate rankings; not empirical graph results.
    rng=np.random.default_rng(724);n=1200;k=17
    X=rng.normal(size=(n,k,8));truth=0.8*X[:,:,0]+1.4*X[:,:,7];pos=np.argmax(truth+rng.gumbel(size=truth.shape),axis=1)
    for i,p in enumerate(pos):X[i,[0,p]]=X[i,[p,0]]
    b,br=fit_readout(X[:800,:,:7]);d,dr=fit_readout(X[:800]);require(br['converged'] and dr['converged'],'Synthetic fit failed')
    rr0=score_metrics(X[800:,:,0])[1][...,0].mean();rrb=score_metrics(X[800:,:,:7]@b)[1][...,0].mean();rrd=score_metrics(X[800:]@d)[1][...,0].mean()
    require(rrd>rrb and rrd>rr0 and d[0]>0 and d[-1]>0,'Synthetic increment recovery failed')
    require(score_metrics(np.array([[0.,0.,1.]]))[0][0]==2.5,'Midrank incorrect')
    print(json.dumps({'status':'PASS_SYNTHETIC_ONLY','mrr_A':float(rr0),'mrr_B':float(rrb),'mrr_D':float(rrd),'coefficients_D':d.tolist(),'no_real_tgn_inference':True}))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['selftest','extract','analyze']);p.add_argument('--r9-results',type=Path);p.add_argument('--dataset',choices=list(LOCKS));p.add_argument('--seed',type=int,choices=range(3));p.add_argument('--root',type=Path);p.add_argument('--r6-scripts',type=Path);p.add_argument('--backbone',type=Path);p.add_argument('--old-runs',type=Path);p.add_argument('--old-lock',type=Path);p.add_argument('--out',type=Path);p.add_argument('--threads',type=int,default=2);a=p.parse_args()
    if a.action=='selftest':selftest()
    else:
        require(a.r9_results is not None and a.out is not None,'Provide R9 results and new output directory');a.r9_gate_sha=gate(a.r9_results)
        if a.action=='analyze':analyze(a.out,a.r9_gate_sha)
        else:
            require(all(getattr(a,k) is not None for k in ('dataset','seed','root','r6_scripts','backbone','old_runs','old_lock')),'Incomplete frozen inputs');require(1<=a.threads<=4,'CPU threads must be 1-4')
            a.out=a.out/a.dataset/f'seed{a.seed}';a.out.mkdir(parents=True,exist_ok=False);extract(a)
