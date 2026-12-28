"""Read-only bindings for R13. Never changes frozen R6/R10 files."""
import hashlib, json, os, sys, importlib, subprocess
from pathlib import Path
from types import SimpleNamespace
import numpy as np
sys.dont_write_bytecode=True

R6 = {
 'Wikipedia': {'events':157474,'split':[110232,23621,23621], 'event_sha':'316beed120ff17518c07cc511504b700ba863b4e7e123829d8ce20e253c8d618','csv_sha':'291b44d59abe3d28c744ba6ae74d246699dc5fee334028d8140a28a13103eecf'},
 'LastFM': {'events':1293103,'split':[905172,193965,193966], 'event_sha':'ae7ed620795d178941a0dba8e638ce77b132551ddeed0aaca8e5255b39f48318','csv_sha':'220d935d5810ff597a9904aba4e01c45af853374dfbd14c098a6de4209180c3b'},
}
R10 = {
 'sx-askubuntu': {'n':508662,'v':617662,'e':726661,'qv':46890,'qt':45284,'nodes':157222,'parent':'4bbb167dda7f4b89fa2d942211ccfe69f5b8b24f0df37e2278827b6608946b13','dev/events.npz':'aefa7f549a334f4d870afa1510bd4650a7d8b335965edf8ff95e0a2bbefa9973','dev/candidates.npz':'76890297c524510d5f1a2ccb742fc80167220c154f16c426bf50a2f259b3d4d3','sealed_test/events.npz':'3704f244ee20cff32f577db99d5dd2548a3e0356ded40fc814426c7772a8720f','sealed_test/candidates.npz':'266654bf540f7c03472f7294b93cef2ca5b9771c89ac70cd51a271e91053b720'},
 'sx-superuser': {'n':776117,'v':942428,'e':1108739,'qv':79345,'qt':77512,'nodes':192409,'parent':'126b2d55d0253c167c0c71e996ae21f76057e7771551e1d6db9aadd147c6aa9a','dev/events.npz':'624a7f02730055768de92d2d9b9a4d01fca21acc4870f4525862515bcab6412a','dev/candidates.npz':'b7ede3d75522b779417edd621ae3204b607c191d71513cf53f8ed04d4e4f6c04','sealed_test/events.npz':'7d73881477efa102b1e87b4b0289701e7f351eccb499821727199a57e092504d','sealed_test/candidates.npz':'ba40f713619d06e7633a441f29de1d3a840e5a3304500af1a9a65556e33d7bec'},
}
RUNNER_SHA='e7f8d2a192c0b49ab9380332dc6ed5f31dcb8cdcb07687b3d422b181ff725ed8'
FROZEN_SHA='0b583c362824842d95b3d0859315e1b2390edcbcf3774f5ae62c743ff624e435'
CONTRACT_SHA='583648a50884a5bd3942be83880f5400761bb7d7ad89933e2e637a1f463453b4'
CAL_SHA='ec76199cbcf6f3cee8d25abbb8a8468854824ca978df2fd73e0d1a54b8432c58'
SAMPLER_SHA='77ffce66524a4e67143db15568baca335733b42a669468bf43cf54f8f9e2a5ba'
OLD_SHA='1d62d11c00e6df99d7037eee35a38e511911d58d8c59787220ae6e0c615641e2'
UPSTREAM={'base3':'f3b0d95efd844a4494c49893125f472633394598','dygformer':'3aacc36b94b8d2d8293d70a74fdf6d39089b4163'}

def need(c,m):
    if not c: raise RuntimeError(m)
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for chunk in iter(lambda:f.read(1048576),b''): h.update(chunk)
    return h.hexdigest()
def check(p,h):
    need(Path(p).is_file(),f'BLOCKED_MISSING_INPUT: {p}')
    got=sha(p); need(got==h,f'HASH_MISMATCH: {p}: {got} != {h}'); return got
def read(p): return json.loads(Path(p).read_text(encoding='utf8'))
def save(p,obj):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x',encoding='utf8') as f: json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False); f.write('\n')
def newdir(p,inputs=()):
    p=Path(p).resolve()
    for root in inputs:
        root=Path(root).resolve(); need(p!=root and root not in p.parents,f'Output under frozen source: {p}')
    p.mkdir(parents=True,exist_ok=False);return p

def verify_repo(root,method):
    root=Path(root).resolve(); rev=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
    need(rev==UPSTREAM[method],f'Wrong upstream commit {rev}')
    need(subprocess.check_output(['git','-C',str(root),'status','--porcelain','--untracked-files=all'],text=True).strip()=='','Upstream checkout is dirty')
    return rev

def source_fingerprints():
    here=Path(__file__).resolve().parent
    return {x.name:sha(x) for x in sorted(here.glob('*.py'))}

def batches(t,start,end,size=200):
    i=start
    while i<end:
        j=min(i+size,end)
        if j<end: j=int(np.searchsorted(t,t[j-1],side='right'))
        need(j<=end and j>i,'Timestamp batch crossed boundary')
        yield slice(i,j);i=j

def bind_r10(args,ds,split):
    # This function is deliberately bound to the actual R10 loader, not a recreated candidate sampler.
    pin=R10[ds];root=Path(args.inputs).resolve();fr=Path(args.frozen).resolve();run=Path(args.runner).resolve();ref=Path(args.reference).resolve()
    check(fr/'r10.py',FROZEN_SHA);check(run/'r10c_runner.py',RUNNER_SHA);check(run/'calibration.py',CAL_SHA);check(ref/'training_contract.json',CONTRACT_SHA)
    check(root/ds/'input.json',pin['parent'])
    splits=['dev'] if split=='dev' else ['dev','sealed_test']
    hashes={}
    for sp in splits:
        for filename in ('events.npz','candidates.npz'):
            rel=f'{sp}/{filename}';hashes[rel]=check(root/ds/rel,pin[rel])
    os.environ['R10_FROZEN_ROOT']=str(fr);os.environ['R10C_REFERENCE_ROOT']=str(ref)
    sys.path.insert(0,str(run));rr=importlib.import_module('r10c_runner')
    need(Path(rr.__file__).resolve()==run/'r10c_runner.py','Wrong runner import')
    need(Path(rr.frozen.__file__).resolve()==fr/'r10.py','Wrong frozen loader import')
    _,receipts=rr.r10c_references();rr.install_bindings(root,ref/'training_contract.json',receipts)
    parent,s,d,t,q,c,n,v,e=rr.frozen.load(root,ds,split)
    s=np.asarray(s,dtype=np.int64);d=np.asarray(d,dtype=np.int64);t=np.asarray(t,dtype=np.float64);q=np.asarray(q,dtype=np.int64);c=np.asarray(c,dtype=np.int64)
    need((int(n),int(v),int(e))==(pin['n'],pin['v'],pin['e']),'Frozen boundaries differ')
    need(s.ndim==d.ndim==t.ndim==1 and len(s)==len(d)==len(t)==(v if split=='dev' else e),'Frozen event length differs')
    need(np.all(np.isfinite(t)) and np.all(np.diff(t)>=0) and np.all(s!=d) and min(s.min(),d.min())>0 and max(s.max(),d.max())<=pin['nodes'],'Invalid event arrays')
    need(t[n-1]<t[n] and (split=='dev' or t[v-1]<t[v]),'Split timestamp violation')
    need(q.ndim==1 and len(q)==pin['qv' if split=='dev' else 'qt'] and np.all(np.diff(q)>0),'Query count/order differs')
    need(q[0]>=(n if split=='dev' else v) and q[-1]<len(t) and c.shape==(len(q),2,100),'Candidate shape or query boundaries differ')
    need(np.all(c>0) and c.max()<=pin['nodes'] and not np.any(c==d[q,None,None]) and not np.any(c==s[q,None,None]),'Candidate identity error')
    need(np.all(np.diff(np.sort(c,axis=2),axis=2)>0),'Duplicate in a frozen pool')
    # Parent candidate-legality audit is inherited through exact byte identity. No resampling.
    x=SimpleNamespace(src=s,dst=d,ts=t,q=q,cand=c,train_end=int(n),val_end=int(v),end=int(e),nodes=int(pin['nodes'])+1,hashes=hashes,runner=rr,ds=ds,split=split)
    return x

def add_common(p):
    for name in ('inputs','frozen','runner','reference','out'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--dataset',choices=list(R10),required=True)

def candidates(x,i): return np.concatenate([np.repeat(x.dst[x.q[i]],2)[:,None],x.cand[i]],axis=1)
def rr_rank(scores):
    scores=np.asarray(scores,dtype=np.float64);need(scores.ndim==3 and scores.shape[1:]==(2,101) and np.all(np.isfinite(scores)),'Non-finite / invalid scores')
    p=scores[:,:,0,None];neg=scores[:,:,1:]
    ranks=1+(neg>p).sum(axis=2)+.5*(neg==p).sum(axis=2)
    auc=(neg<p).mean(axis=2)+.5*(neg==p).mean(axis=2)
    from scipy.special import logsumexp
    nll=logsumexp(scores,axis=2)-scores[:,:,0]
    return ranks,auc,nll

def aggregate(rank,auc=None,nll=None,mask=None):
    if mask is None: mask=np.ones(len(rank),bool)
    need(mask.any(),'Empty metric subset')
    r=rank[mask];out={'queries':int(len(r)),'mrr':np.mean(1/r,axis=0).tolist()}
    for k in (1,3,10):out['hits'+str(k)]=(r<=k).mean(axis=0).tolist()
    if auc is not None:out['auc']=auc[mask].mean(axis=0).tolist()
    if nll is not None:out['nll']=nll[mask].mean(axis=0).tolist()
    return out

def val_mask(x): return x.ts[x.q]<x.ts[x.q[len(x.q)//2]]

def verify_after(x,args):
    for rel,h in x.hashes.items():check(Path(args.inputs)/x.ds/rel,h)
