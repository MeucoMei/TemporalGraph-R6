"""DyGFormer upstream architecture with R10's exact training sampler and scoring.
No novel architecture. The GPU path must pass the server-side pilot before training.
"""
import importlib,random,sys,time
from pathlib import Path
from types import SimpleNamespace, MethodType
import numpy as np
from r13_common import need,check,sha,verify_repo,batches,rr_rank,aggregate,val_mask,candidates,SAMPLER_SHA,OLD_SHA

# Two predeclared standard sequence budgets; selection only on early validation.
GRID=[{'seq_len':32,'patch_size':2,'time_dim':100,'channel_dim':50,'layers':2,'heads':2,'dropout':.1},
      {'seq_len':64,'patch_size':4,'time_dim':100,'channel_dim':50,'layers':2,'heads':2,'dropout':.1}]
EPOCHS=50;PATIENCE=5;LR=1e-4;MICRO=128
class PastNeighbors:
    """DyGLib's first-hop input interface, preserving R10 event IDs and float64 cutoffs."""
    sample_neighbor_strategy='recent';seed=None
    def __init__(self,x,seq_len):
        s,d,t=x.src,x.dst,x.ts;keys=np.r_[s,d];times=np.r_[t,t];o=np.lexsort((times,keys));self.off=np.r_[0,np.cumsum(np.bincount(keys,minlength=x.nodes))];self.ns=np.r_[d,s][o];self.es=np.tile(np.arange(1,len(t)+1,dtype=np.int64),2)[o];self.ts=times[o];self.max_past=seq_len-1
    def get_all_first_hop_neighbors(self,node_ids,node_interact_times):
        nn=[];ee=[];tt=[]
        for u,t in zip(node_ids,node_interact_times,strict=True):
            lo,hi=self.off[int(u):int(u)+2];k=lo+int(np.searchsorted(self.ts[lo:hi],t,side='left'));i=max(lo,k-self.max_past)
            need(not np.any(self.ts[i:k]>=t),'Non-past neighbor');nn.append(self.ns[i:k].copy());ee.append(self.es[i:k].copy());tt.append(self.ts[i:k].copy())
        return nn,ee,tt

def imports(repo,r6,x):
    import torch
    verify_repo(repo,'dygformer')
    for filename,h in x.runner.frozen.ENGINE.items():
        if filename=='r6_wiki_control_samplers.py':
            # R10-C binds the old source and updates ENGINE to the repaired source.
            need(x.runner.CAUSAL_SOURCE==filename,'R10-C causal source binding mismatch')
            need(x.runner.CAUSAL_OLD==OLD_SHA and x.runner.CAUSAL_NEW==SAMPLER_SHA,'R10-C sampler registration mismatch')
            need(h==SAMPLER_SHA,'R10-C repaired engine sampler hash mismatch')
            check(Path(r6)/filename,SAMPLER_SHA)
        else:check(Path(r6)/filename,h)
    sys.path.insert(0,str(Path(r6).resolve()));sam=importlib.import_module('r6_wiki_control_samplers')
    need(Path(sam.__file__).resolve()==Path(r6).resolve()/'r6_wiki_control_samplers.py','Wrong R10 training sampler source')
    sampler=x.runner.frozen.sampler_class(sam)
    sys.path.insert(0,str(Path(repo).resolve()));dy=importlib.import_module('models.DyGFormer');mod=importlib.import_module('models.modules')
    need(Path(dy.__file__).resolve()==Path(repo).resolve()/'models/DyGFormer.py','Wrong DyGFormer source')
    need(Path(mod.__file__).resolve()==Path(repo).resolve()/'models/modules.py','Wrong DyGFormer scoring source')
    return torch,sampler,dy.DyGFormer,mod.MergeLayer

def seed_everything(torch,seed):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic=True;torch.backends.cudnn.benchmark=False

def fixed_padding(self,node_ids,node_interact_times,nodes_neighbor_ids_list,nodes_edge_ids_list,nodes_neighbor_times_list,patch_size=1,max_input_sequence_length=256):
    # Explicit protocol adapter: fixed patch-aligned width so a pair's score
    # does not depend on other candidates in the same microbatch. Keep timestamps
    # float64 until upstream get_features subtracts them and converts the delta.
    w=int(max_input_sequence_length);need(w>1 and w%patch_size==0,'Invalid sequence width')
    n=len(node_ids);ids=np.zeros((n,w),np.int64);edges=np.zeros((n,w),np.int64);ts=np.zeros((n,w),np.float64)
    ids[:,0]=node_ids;ts[:,0]=node_interact_times
    for i,(a,b,c) in enumerate(zip(nodes_neighbor_ids_list,nodes_edge_ids_list,nodes_neighbor_times_list,strict=True)):
        need(len(a)==len(b)==len(c),'Invalid history');a=a[-(w-1):];b=b[-(w-1):];c=c[-(w-1):];k=len(a)
        need(np.all(np.asarray(c)<node_interact_times[i]),'Non-past history in padding');ids[i,1:k+1]=a;edges[i,1:k+1]=b;ts[i,1:k+1]=c
    return ids,edges,ts

def make_model(x,cfg,dy,merge,torch,device):
    # Same zero features as original R10 (node 172, edge 1), padding ID 0.
    node=np.zeros((x.nodes,172),np.float32);edge=np.zeros((len(x.ts)+1,1),np.float32)
    g=PastNeighbors(x,cfg['seq_len']);m=dy(node,edge,g,time_feat_dim=cfg['time_dim'],channel_embedding_dim=cfg['channel_dim'],patch_size=cfg['patch_size'],num_layers=cfg['layers'],num_heads=cfg['heads'],dropout=cfg['dropout'],max_input_sequence_length=cfg['seq_len'],device=device)
    m.pad_sequences=MethodType(fixed_padding,m)
    model=torch.nn.ModuleList([m,merge(172,172,172,1)]).to(device)
    return model,SimpleNamespace(src=x.src,dst=x.dst,ts=x.ts,node=node,edge=edge,train_end=x.train_end,val_end=x.val_end)

def logits(model,s,d,t):
    z1,z2=model[0].compute_src_dst_node_temporal_embeddings(src_node_ids=s,dst_node_ids=d,node_interact_times=t)
    return model[1](input_1=z1,input_2=z2).reshape(-1)

def score_queries(x,model,torch,mask=None):
    model.eval();ind=np.arange(len(x.q)) if mask is None else np.flatnonzero(mask);r=np.empty((len(ind),2));a=np.empty_like(r);nll=np.empty_like(r)
    with torch.no_grad():
        for start in range(0,len(ind),8):
            ix=ind[start:start+8];q=x.q[ix];ids=np.concatenate((np.repeat(x.dst[q,None,None],2,axis=1),x.cand[ix]),axis=2);s=np.repeat(x.src[q],202);t=np.repeat(x.ts[q],202);d=ids.ravel();z=[]
            for j in range(0,len(d),MICRO):z.append(logits(model,s[j:j+MICRO],d[j:j+MICRO],t[j:j+MICRO]).detach().cpu().numpy())
            z=np.concatenate(z).reshape(len(ix),2,101);rr,aa,nn=rr_rank(z);r[start:start+len(ix)]=rr;a[start:start+len(ix)]=aa;nll[start:start+len(ix)]=nn
    return r,a,nll

def train_epoch(x,data,model,sampler_class,torch,seed,epoch,opt,pilot=False):
    import torch.nn.functional as F
    seed_everything(torch,seed*1000+epoch);sampler=sampler_class(data,seed,epoch,'fixed_50pct',EPOCHS);model.train();seen=neg_seen=0;beg=time.perf_counter();sampler_s=0.;bcount=0
    for bcount,sl in enumerate(batches(x.ts,0,x.train_end),1):
        ti=time.perf_counter();neg_s,neg_d=sampler.select(sl);sampler_s+=time.perf_counter()-ti
        s,d,t=x.src[sl],x.dst[sl],x.ts[sl];n=len(s);need(neg_s.shape==neg_d.shape==(n,8),'Training budget changed');valid=neg_d.ravel()!=0;nn=int(valid.sum());opt.zero_grad(set_to_none=True)
        # Weighted microbatch sums retain the one update per R10 batch and mean-positive
        # plus mean-negative BCE objective. Different dropout realization is declared.
        for ss,dd,tt,label in [(s,d,t,True),(neg_s.ravel()[valid],neg_d.ravel()[valid],np.repeat(t,8)[valid],False)]:
            total=len(ss)
            for i in range(0,total,MICRO):
                z=logits(model,ss[i:i+MICRO],dd[i:i+MICRO],tt[i:i+MICRO]);loss=F.softplus(-z if label else z).sum()/total
                need(bool(torch.isfinite(loss)),'Nonfinite DyGFormer loss');loss.backward()
        opt.step();seen+=n;neg_seen+=nn
        if pilot and bcount==20:break
    torch.cuda.synchronize();need(pilot or seen==x.train_end,'Training did not replay full frozen prefix')
    if not pilot:
        exp={'sx-askubuntu':16893854.,'sx-superuser':1372363.}[x.ds]
        need(sampler.calibrated_at==exp,'R10 causal calibration boundary mismatch')
    if hasattr(sampler_class,'_r10c_instances'):sampler_class._r10c_instances.clear()
    return {'epoch':epoch,'positives':seen,'negative_slots':neg_seen,'batches':bcount,'seconds':time.perf_counter()-beg,'sampler_seconds':sampler_s,'peak_allocated_bytes':int(torch.cuda.max_memory_allocated()),'calibrated_at':None if sampler.calibrated_at is None else float(sampler.calibrated_at)}

def gpu_check(torch):
    need(torch.cuda.is_available() and torch.cuda.device_count()==1,'BLOCKED_GPU: expose exactly one authorized idle CUDA device')
    free,total=torch.cuda.mem_get_info();need(free>=.90*total,'GPU memory admission failed');return 'cuda:0'

def pilot_dy(x,repo,r6):
    torch,sampler,dy,merge=imports(repo,r6,x);device=gpu_check(torch);rows=[]
    for cfg in GRID:
        seed_everything(torch,0);model,data=make_model(x,cfg,dy,merge,torch,device);opt=torch.optim.Adam(model.parameters(),lr=LR);torch.cuda.reset_peak_memory_stats();a=train_epoch(x,data,model,sampler,torch,0,0,opt,pilot=True)
        mask=np.arange(len(x.q))<64;r,u,n=score_queries(x,model,torch,mask=mask);rows.append({'config':cfg,'training':a,'validation_smoke':aggregate(r,u,n)});del model,data,opt;torch.cuda.empty_cache()
    return {'status':'PILOT_ONLY','config_pilots':rows,'no_checkpoint_selected':True}

def fit_dy(x,repo,r6,out):
    torch,sampler,dy,merge=imports(repo,r6,x);device=gpu_check(torch);rows=[];best=None;selected=None
    for ci,cfg in enumerate(GRID):
        cfg_rows=[]
        for seed in range(3):
            root=out/f'config{ci}'/f'seed{seed}';root.mkdir(parents=True,exist_ok=False);seed_everything(torch,seed);model,data=make_model(x,cfg,dy,merge,torch,device);opt=torch.optim.Adam(model.parameters(),lr=LR);torch.cuda.reset_peak_memory_stats();history=[];best_key=None;best_epoch=None
            for epoch in range(EPOCHS):
                if best_epoch is not None and epoch-best_epoch>PATIENCE:break
                cost=train_epoch(x,data,model,sampler,torch,seed,epoch,opt);beg=time.perf_counter();r,a,n=score_queries(x,model,torch,mask=val_mask(x));m=aggregate(r,a,n);cost.update(selection=m,validation_seconds=time.perf_counter()-beg);history.append(cost);key=(m['mrr'][1],m['mrr'][0]);print(x.ds,'dygformer',ci,seed,cost,flush=True)
                if best_key is None or key>best_key:
                    best_key=key;best_epoch=epoch;torch.save(model.state_dict(),root/'best.pt')
            need(best_epoch is not None,'No validation checkpoint');model.load_state_dict(torch.load(root/'best.pt',map_location=device,weights_only=True));r,a,n=score_queries(x,model,torch);np.savez_compressed(root/'validation_ranks.npz',event_index=x.q,ranks=r,auc=a,nll=n)
            cfg_rows.append({'seed':seed,'best_epoch':best_epoch,'selection':aggregate(r,a,n,mask=val_mask(x)),'full_validation':aggregate(r,a,n),'history':history,'checkpoint':str((root/'best.pt').relative_to(out)),'sha256':sha(root/'best.pt')})
            del model,data,opt;torch.cuda.empty_cache()
        rows.append({'index':ci,'config':cfg,'seeds':cfg_rows});ms=np.mean([q['selection']['mrr'] for q in cfg_rows],axis=0);key=(float(ms[1]),float(ms[0]))
        if best is None or key>best:best=key;selected=ci
    return {'grid':rows,'selected':GRID[selected],'selected_index':selected,'checkpoint_files':[{'path':q['checkpoint'],'sha256':q['sha256'],'seed':q['seed']} for q in rows[selected]['seeds']]}

def test_dy(x,repo,r6,dev,receipt,out):
    torch,sampler,dy,merge=imports(repo,r6,x);device=gpu_check(torch);rows=[]
    for ck in receipt['checkpoint_files']:
        p=dev/ck['path'];check(p,ck['sha256']);model,data=make_model(x,receipt['selected'],dy,merge,torch,device);model.load_state_dict(torch.load(p,map_location=device,weights_only=True));beg=time.perf_counter();r,a,n=score_queries(x,model,torch);np.savez_compressed(out/f'seed{ck["seed"]}_ranks.npz',event_index=x.q,ranks=r,auc=a,nll=n);rows.append({'seed':ck['seed'],'metrics':aggregate(r,a,n),'seconds':time.perf_counter()-beg});del model,data;torch.cuda.empty_cache()
    return rows
