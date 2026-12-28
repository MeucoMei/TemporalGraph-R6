"""CPU-only P2 data contract. Frozen functions loaded by AST, no network code or torch."""
from pathlib import Path as P
import sys,os,ast,types,json,csv,time,datetime,hashlib,resource
import numpy as np, scipy
from scipy.special import logsumexp
from scipy.optimize import minimize
W=P('/work'); O=P('/out'); I=P('/inputs'); S=P('/sx'); A=P('/orig'); L=P('/seal')
sites=['sx-askubuntu','sx-superuser']
pools=['ordinary','difficult']
origarms=['A','T','B','D','H_B','H_D','Count','Day','Month','Recency','EdgeMemory']
newarms=['H_BR','H_DR','BR','DR']
latearms=['H_B','H_D','B','D']+newarms
def req(ok,msg):
    if not ok:raise ValueError(str(msg))
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
checked={}
def pin(p,h):
    req(sha(p)==h,'SHA mismatch '+str(p))
    checked[str(p)]=h;return p
def recheck():
    for p,h in list(checked.items()):pin(p,h)
def read(f):return json.loads(P(f).read_bytes())
def dump(p,x):
    with open(p,'x') as f:json.dump(x,f,ensure_ascii=False,indent=2,allow_nan=False,default=lambda z:z.tolist() if hasattr(z,'tolist') else str(z))
def rows(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def csvout(p,values):
    with open(p,'x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]));w.writeheader();w.writerows(values)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def log(*a):print(now(),*a,flush=True)
def runtime():
    u=resource.getrusage(resource.RUSAGE_SELF)
    return dict(utc=now(),wall_s=time.monotonic()-t0,peak_kib=u.ru_maxrss,user_s=u.ru_utime,system_s=u.ru_stime,python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,cuda_visible=os.environ.get('CUDA_VISIBLE_DEVICES'),gpu_devices=len(list(P('/dev').glob('nvidia*'))),torch_imported='torch' in sys.modules)
def loadfn(f,ns):
    tree=ast.parse(f.read_text())
    fns=[z for z in tree.body if isinstance(z,ast.FunctionDef) and z.name in ns]
    req(len(fns)==len(ns),'frozen function count')
    space=dict(np=np,sys=sys,Path=P,__file__=str(f),require=req,logsumexp=logsumexp,minimize=minimize)
    exec(compile(ast.Module(fns,[]),str(f),'exec'),space)
    return [space[x] for x in ns]
t0=time.monotonic()
req(not list(P('/dev').glob('nvidia*')) and os.environ.get('CUDA_VISIBLE_DEVICES')=='' and np.__version__=='1.26.4','CPU contract')
proto=sha(pin(W/'protocol.md','8f661802dc0d8ed0c657978951d78fa406319478e6942f87ce9c36bc6de77413'))
for line in (W/'ref.sha256').read_text().splitlines():
    h,n=line.split(None,1);pin(W/n,h)
bindings=read(W/'ref/bindings.json')
release=read(pin(A/'release.json',bindings['R10_release']))
req(release['status']=='TEST_RELEASED' and not release['selection_uses_test'],'run05 lock')
sums={s.split(maxsplit=1)[1]:s.split()[0] for s in pin(A/'SHA256SUMS',bindings['R10_public_manifest']).read_text().splitlines()}
manifest=read(pin(A/'private_sha256_manifest.json',bindings['R10_private_manifest']))
req(sums['results/private_sha256_manifest.json']==bindings['R10_private_manifest'] and sums['results/release.json']==bindings['R10_release'],'manifest linkage')
for n,h in release['identity']['frozen_r10_sx_identity'].items():pin(S/n,h)
for n,h in {'readout':'7302aa0fbacb0cccf22588257e349ed6a870e4b72f50df35cc2defd0a4e36a3a','diagnose':'2af2fc359d54014d11cd1aa94bd19aa327eeba5fdb0c171744e112a013cda0e4','analyze':'1b11d9fc62e2c377cc574a2bc5a9cb4b3a417770a537fd9f500f22e23d4a55bf'}.items():pin(S/'source'/(n+'.py'),h)
pin(A/'contract.py','4e642d759e0fc122f29fbe751a8ce8ccdd37d4293cb0a12ef9caef0591606430')
pin(A/'train.py','46636ae6cc3fe6eae5b23517bd152440d6df5caee29740b1f6215641dedd6be5')
pin(A/'adapter.py',release['identity']['r10c_adapter_sha256'])
pin(A/'contract.json',release['identity']['r10c_training_contract_sha256'])
pin(A/'calibration.py',release['identity']['r10c_calibration_code_sha256'])
# Import only exact named CPU functions from hash-bound files.
feat,=loadfn(S/'source/diagnose.py',['feat'])
sys.modules['diagnose']=types.SimpleNamespace(feat=feat)
features,=loadfn(S/'prepare.py',['features'])
ranges,=loadfn(A/'contract.py',['ranges'])
fitread,score=loadfn(S/'source/readout.py',['fit_readout','score_metrics'])
histfit,=loadfn(S/'r10.py',['history_fit'])
def receipt(ds,rel):
    return read(pin(A/ds/rel,sums['receipts/'+ds+'/'+rel]))
def load_data(ds,test=False):
    meta=read(pin(I/ds/'input.json',release['datasets'][ds]['input_sha256']))
    req(meta['dataset']==ds and meta['prepare_sha256']==sha(S/'prepare.py'),'input identity')
    label='sealed_test' if test else 'dev'
    def take(stage,file,keys):
        n=stage+'/'+file+'.npz'
        with np.load(pin(I/ds/n,meta['files'][n]),allow_pickle=False) as z:return [z[k] for k in keys]
    s,d,t=take(label,'events',['src','dst','ts'])
    q,c=take(label,'candidates',['q','cand'])
    n,v,e=np.cumsum(meta['split_counts']).tolist()
    req(len(s)==len(d)==len(t)==(e if test else v) and t[n-1]<t[n] and np.all(np.diff(t)>=0) and np.all(s!=d),'time prefix')
    if test:
        req(t[v-1]<t[v],'split')
        for old,b in zip(take('dev','events',['src','dst','ts']),[s,d,t]):req(np.array_equal(old,b[:v]),'prefix')
    req(q.min()>=(v if test else n) and q.max()<len(t) and np.all(np.diff(q)>0) and c.shape==(len(q),2,100) and len(q)==meta['coverage']['2' if test else '1']['eligible'],'queries')
    req(np.all((c>0)&(c<=meta['nodes'])),'candidate domain')
    # Check complete, unique warm-first query identity independent of sampler code.
    key=s.astype(np.int64)*(meta['nodes']+1)+d
    ix=np.unique(key,return_index=True)[1]
    ix=np.sort(ix[ix>=(v if test else n)])
    sf=np.full(meta['nodes']+1,np.inf);df=sf.copy()
    np.minimum.at(sf,s,t);np.minimum.at(df,d,t)
    valid=ix[(sf[s[ix]]<t[ix]) & (df[d[ix]]<t[ix])]
    req(meta['coverage']['2' if test else '1']['insufficient_risk']==0 and np.array_equal(valid,q),'warm first-link completeness')
    return meta,s,d,t,q,c,n,v,e
def getz(ds,j,q,lab):
    root=A/ds/f'seed{j}'
    rel=lab+'_logits_PRIVATE.npz'
    fn=pin(root/rel,manifest[ds+f'/seed{j}/'+rel])
    ex=receipt(ds,f'seed{j}/'+lab+'_export.json')
    if lab=='validation':
        cfg=ex['identity']
        req(ex['status']=='PASS' and ex['exact_parity'] and not ex['test_scores_read'] and cfg['seed']==j and cfg['dataset']==ds and cfg['config']['batch']==200 and cfg['r10_identity']==release['identity'] and ex['logits_sha256']==sha(fn) and release['datasets'][ds]['exports'][str(j)]==sha(root/'validation_export.json'),'validation receipt')
        fr=receipt(ds,f'seed{j}/fit_receipt.json')
        req(sha(root/'fit_receipt.json')==ex['fit_sha256'] and fr['checkpoint_sha256']==ex['checkpoint_sha256']==manifest[ds+f'/seed{j}/best.pt'],'fit receipt')
        req(len(fr['epochs'])>fr['best_epoch']>=0,'epoch')
    else:
        req(ex['status']=='COMPLETE' and ex['test_logits_sha256']==sha(fn) and ex['release_sha256']==bindings['R10_release'] and ex['no_neural_fit'] and ex['queries']==len(q),'locked test receipt')
        receipt(ds,f'seed{j}/test_claim.json')
        req(ex['test_claim_sha256']==sha(root/'test_claim.json'),'test claim')
    with np.load(fn,allow_pickle=False) as f:
        req(np.array_equal(f['q'],q),'logit queries')
        z=f['z']
    req(z.shape==(len(q),2,101) and np.isfinite(z).all(),'logit shape/value')
    if lab=='validation':
        vn=f'seed{j}/validation_ranks.npz'
        with np.load(pin(A/ds/vn,manifest[ds+'/'+vn]),allow_pickle=False) as f:
            req(np.array_equal(f['event_index'],q) and np.array_equal(f['ranks'],score(z)[0]) and ex['validation_ranks_sha256']==manifest[ds+'/'+vn],'validation parity')
    return z
def history(s,d,t,q,c):
    X,R=features(s,d,t,q,c)
    req(np.all(R[:,:,:,3]<t[q,None,None]) and np.all(X[:,0,0]==X[:,1,0]),'strict past')
    rec=-np.log1p((t[q,None,None]-R[...,3])/86400.)
    return X,R,rec
def design(a,x,r,z=None):
    k=7 if 'D' in a else 6
    vs=[x[...,:k]]
    if not a.startswith('H_'):vs.insert(0,z[...,None])
    if a.endswith('R'):vs.append(r[...,None])
    return np.concatenate(vs,axis=-1)
def datahash(x):return hashlib.sha256(np.ascontiguousarray(x).view(np.uint8)).hexdigest()
def existing(ds):
    rel=release['datasets'][ds]
    rr=receipt(ds,'readouts/receipt.json')
    req(rr['status']=='PASS' and rr['fits']==11 and not rr['test_scores_read'] and sha(A/ds/'readouts/receipt.json')==rel['readout_receipt_sha256'],'readout status')
    h=receipt(ds,'readouts/history.json')
    req(rr['history_sha256']==sha(A/ds/'readouts/history.json'),'history coefficients')
    b={}
    for j in range(3):
        a=receipt(ds,f'readouts/seed{j}.json')
        req(rr['seed_sha256'][str(j)]==sha(A/ds/f'readouts/seed{j}.json') and a['export_sha256']==rel['exports'][str(j)] and not a['test_scores_read'],'readout fit')
        for name,model in {**a['fits'],**h}.items():
            req(model['converged'],'old convergence')
            b[name,j]=np.asarray(model['coefficients'])
    return b
