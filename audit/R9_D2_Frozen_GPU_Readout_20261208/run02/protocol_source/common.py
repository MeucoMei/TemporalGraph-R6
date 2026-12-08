"""D2 frozen bindings and CPU-only audit helpers. No torch or optimizer import."""
import hashlib, json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
SOURCE_PINS = {
    'readout.py':'7302aa0fbacb0cccf22588257e349ed6a870e4b72f50df35cc2defd0a4e36a3a',
    'diagnose.py':'2af2fc359d54014d11cd1aa94bd19aa327eeba5fdb0c171744e112a013cda0e4',
    'analyze.py':'1b11d9fc62e2c377cc574a2bc5a9cb4b3a417770a537fd9f500f22e23d4a55bf',
    'PROTOCOL_READOUT_CN.md':'ba1bacfee1275efad8a878e13a0fe1f04e53fd8dc8ccc657f8ce2463d5e61483',
}

GATE_PINS = {
    'summary.json':'053a1fe5999e994d985a2ef56d5ea63622bc2a6e951aaf7b6c5feb9578b5b820',
    'LastFM/execution.json':'dae5ad15a1c54ede2232c7729dd5598b3839e65f05865a6796ec592cca4b9e2e',
    'LastFM/input_audit.json':'dc032dc3ebe2d8509e3eaf88028c092920999a5aa6ce6d54c29b63875ddccf1d',
    'Reddit/execution.json':'1ea110c2a0685e7b9bbbc99c2dac7a0e987c4bde5f5e52b3104dfff62f52f811',
    'Wikipedia/execution.json':'13ac0b412baba9d370abb5a1e1d0f05d7ad605f2320b387358c0fc1eed559b6d',
}

IMAGE = 'sha256:7693a9e0f67b5d94d15d694bbbc2fe4a8492f0de4186c3eb5a59f1f85ec8189a'

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def sha(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def save(p,v):
    with Path(p).open('x',encoding='utf-8') as f: json.dump(v,f,indent=2,ensure_ascii=False,allow_nan=False); f.write('\n')

def verify_pins(root,pins):
    for name,h in pins.items(): require(sha(root/name)==h,'Frozen input mismatch: '+name)

PINS={'Wikipedia':('316beed120ff17518c07cc511504b700ba863b4e7e123829d8ce20e253c8d618','70ae9e8bb1e0c9dcd3ae77100383b1998f2c862b15ef4dbd54928453e6b424c7',[110232,23621,23621]),'LastFM':('ae7ed620795d178941a0dba8e638ce77b132551ddeed0aaca8e5255b39f48318','196a0076709289cacd2238109d4348463b61ac64aa319d126daca916bd16cf96',[905172,193965,193966])}

LOCKS={'Wikipedia':'2d7817608f8c9578097f1f75e1c79241c3e09460a0f19260326b35dcb788f542','LastFM':'69975c8ba13090619672e708c7ae4f2b2bb1e1168a3c2df5e944df3787b67606'}

ENGINE={'r6_wiki_control_train.py':'46636ae6cc3fe6eae5b23517bd152440d6df5caee29740b1f6215641dedd6be5','r6_wiki_control_samplers.py':'1d62d11c00e6df99d7037eee35a38e511911d58d8c59787220ae6e0c615641e2','r6_wiki_control_contract.py':'4e642d759e0fc122f29fbe751a8ce8ccdd37d4293cb0a12ef9caef0591606430','verify_r6_candidates.py':'9499747f6064b5a1c40d6488d596f8e52be5feb269a3f2022fa1346380aead45','r6_tgn_reference_SHA256.txt':'5fc904e1a71687045b44b2b7028ce96b5b271f87346b63535653b940efc9544a'}

FEATURE_PINS={'Wikipedia':('cb36f4746e148e63a5754152046f40f7deb256143cd1a0058e26f799f71962e1','e44f2ee337c69ab3e00ea7e0f73b6343ac69d202d2ca3def097989559eee006d'),'LastFM':('99e06b93e08bc8cbc723aa37d511f75e4f9c2d8b38747e28b04b5c9a7718b64a','b768cf09733a244e1474fc6f08334cc3374e40cbdc18f4464e1e2c3c21259a01')}

BACKBONE='d55bbe678acabb9fc3879c408fd1f2e15919667c'

def read(p):return json.loads(Path(p).read_text(encoding='utf8'))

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

ROOT=Path(__file__).resolve().parent
DATASETS=('Wikipedia','LastFM')
ORDER=tuple((d,s) for d in DATASETS for s in range(3))

def gate(root):
    verify_pins(ROOT/'source',SOURCE_PINS)
    verify_pins(root,GATE_PINS)
    s=read(root/'summary.json')
    require(set(s['completed_datasets'])=={'Wikipedia','Reddit','LastFM'} and s['core_holm_family']==24 and not s['lastfm_pending'] and not s['test_scores_read'],'R9 completion mismatch')
    g={r['dataset']:r['diagnostic_pass'] for r in s['diagnostic_gates'] if r['contrast']=='CT-C'}
    require(g.get('Wikipedia') and g.get('LastFM'),'R9 dual gate not supported')
    for ds in ('Wikipedia','Reddit','LastFM'):
        r=read(root/ds/'execution.json');require(r['fits']==r['converged']==21 and not r['gpu_used'] and not r['test_scores_read'],'R9 incomplete')
    a=read(root/'LastFM/input_audit.json');require(a['sha256']==PINS['LastFM'][0] and a['r6_validation_sha256']==PINS['LastFM'][1] and a['split_counts']==PINS['LastFM'][2] and not a['test_scores_read'] and a['test_rows_processed']==0,'LastFM provenance mismatch')
    return GATE_PINS['summary.json']

def exact_ranks(z):
    require(z.ndim==3 and z.shape[1:]==(2,101) and np.isfinite(z).all(),'Invalid logits')
    delta=z[...,0,None]-z[...,1:]
    return 1+(delta<0).sum(-1)+.5*(delta==0).sum(-1)

def parity(z,old):
    rank=exact_ranks(z);require(old.shape==rank.shape and np.isfinite(old).all() and np.all((old>=1)&(old<=101)),'Invalid old ranks')
    frac=(rank==old).mean(0);err=np.abs((1/rank).mean(0)-(1/old.astype(float)).mean(0))
    return {'queries':len(rank),'exact_rank_fraction':frac.tolist(),'mrr_absolute_error':err.tolist(),'mismatched_queries':(rank!=old).sum(0).tolist(),'max_abs_rank_shift':np.max(np.abs(rank-old),axis=0).tolist(),'passed':bool(np.all(frac>=.999) and np.all(err<=.0001))}

def bind_old(a,eng):
    require(sha(a.old_lock)==LOCKS[a.dataset],'Old lock mismatch');lock=read(a.old_lock)
    require(lock['status']=='REVIEWED_VALIDATION_LOCK' and lock['scope']==a.dataset,'Old lock identity mismatch')
    if a.dataset=='Wikipedia':
        gp=a.old_runs/'frozen_gate_diagnosis.json';require(sha(gp)==lock['gate_receipt_sha256'] and read(gp)['selection_uses_test'] is False,'Old gate mismatch')
    else: require(lock['selection_uses_test'] is False,'Old selection mismatch')
    f=a.old_runs/'fixed_50pct'/f'seed{a.seed}';r=read(f/'fit_receipt.json');b=lock['methods']['fixed_50pct'][str(a.seed)]
    require(b['source_method']=='fixed_50pct' and b['formal_fit_verified'],'Wrong arm')
    require(sha(f/'best.pt')==b['checkpoint_sha256']==r['checkpoint_sha256'] and sha(f/'fit_receipt.json')==b['fit_receipt_sha256'],'Frozen checkpoint/fit mismatch')
    rh=sha(f/'validation_ranks.npz');require(rh==r['validation_rank_sha256']==b.get('validation_rank_sha256',rh),'Frozen validation rank mismatch')
    require(r['status']=='FIT_AND_VALIDATION_COMPLETE' and r['identity']['method']=='fixed_50pct' and r['identity']['seed']==a.seed and r['identity']['backbone']==BACKBONE and r['identity']['config']==eng.CONFIG,'Frozen fit identity mismatch')
    return f,r,{'old_lock_sha256':LOCKS[a.dataset],'checkpoint_sha256':b['checkpoint_sha256'],'fit_receipt_sha256':b['fit_receipt_sha256'],'original_validation_rank_sha256':rh,'event_sha256':PINS[a.dataset][0],'candidate_sha256':PINS[a.dataset][1]}

def export_paths(root,d,s):return root/'extract'/d/f'seed{s}'

def validate_export(root,d,s,gh):
    p=export_paths(root,d,s);r=read(p/'export_receipt.json')
    require(r['status']=='VALIDATION_LOGITS_SEALED' and r['dataset']==d and r['seed']==s and r['r9_gate_sha256']==gh and r['gpu_inference_only'] is True and r['neural_fit'] is False and r['test_scores_read'] is False,'Invalid export receipt')
    require(r['bindings']['old_lock_sha256']==LOCKS[d] and r['bindings']['event_sha256']==PINS[d][0] and r['bindings']['candidate_sha256']==PINS[d][1],'Export binding mismatch')
    require(sha(p/'parity.json')==r['parity_sha256'] and sha(p/'validation_logits_PRIVATE.npz')==r['logits_sha256'] and sha(p/'environment.json')==r['environment_sha256'],'Export bytes changed')
    env=read(p/'environment.json');require(env['image_pin']==IMAGE and env['torch']=='2.6.0+cu124' and env['numpy']=='1.26.4' and env['visible_devices']==1 and 'RTX 3090' in env['gpu'],'Export runtime mismatch')
    v=read(p/'parity.json');require(v['queries']==(1345 if d=='Wikipedia' else 19648) and v['bindings']==r['bindings'] and v['test_scores_read'] is False and v['neural_fit'] is False and v['passed'] is True and len(v['exact_rank_fraction'])==len(v['mrr_absolute_error'])==2 and all(x>=.999 for x in v['exact_rank_fraction']) and all(x<=.0001 for x in v['mrr_absolute_error']),'Export parity not passed')
    return {'dataset':d,'seed':s,'receipt_sha256':sha(p/'export_receipt.json'),'logits_sha256':r['logits_sha256'],'parity_sha256':r['parity_sha256']}

def all_exports(root,gh):
    return [validate_export(root,d,s,gh) for d,s in ORDER]
