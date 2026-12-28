"""DNC email external replication. Original functions pinned, CPU dispatch only."""
from core import *
import gzip,io,inspect,importlib.util
from types import SimpleNamespace
DIR=P('/p3')
protocol=sha(pin(DIR/'protocol.md','31e169dd424f90a7e38c81a1a16da54694518760a7d7b59324cb4b280785f744'))
ext='email-dnc'
extroot=P('/ext')
pin(S/'prepare.py','1746e40fc7a0b4fd3253dda9c1ce328ae9d0ed98a3d37fb36e1834a7466d8832')
pin(S/'r10.py','0b583c362824842d95b3d0859315e1b2390edcbcf3774f5ae62c743ff624e435')
pin(W/'core.py','c4a9d8b1dfd00d34802252e52708e9e10304eb128fe1264e8ec0740c17dffd41')
pin(W/'ref.sha256','90337fc159c79fb9c3516e6b53b634198d083db70eda7efc5f7775472b344301')
pin(P('/pinned/calibration.py'),'ec76199cbcf6f3cee8d25abbb8a8468854824ca978df2fd73e0d1a54b8432c58')
sys.path.insert(0,'/pinned')
import calibration as cal,prepare as prep,r10
def admission():
    import zipfile
    gz=pin(P('/raw.zip'),'394493753b236d90ca45bc5d103efc3a8614e9b936a61e20e74fe4480117392c')
    with zipfile.ZipFile(gz) as z:buf=z.read('email-dnc.edges')
    req(hashlib.sha256(buf).hexdigest()=='22e2a43ee8f1cebbe47fb25f9404074e18b526253d91da824a1a6860295ffd8c','edges hash')
    vals=np.loadtxt(io.StringIO(buf.decode('utf-8-sig')),delimiter=',')
    req(vals.shape==(39264,3) and np.isfinite(vals).all() and np.all(vals==vals.astype('i8')),'edge format')
    s,d,t,n,v,nn,loops=prep.prepare_events(vals,(39264,1891))
    req((len(t),nn,loops,n,v)==(37421,1866,1843,26198,31808),'structure')
    sets,counts=prep.make_candidates(s,d,t,n,v,nn,5)
    for q,c in sets.values():
        X,H=features(s,d,t,q,c)
        req(np.all(H[...,3]<t[q,None,None]),'time')
    q,c=sets[1]
    early=t[q]<t[q[len(q)//2]]
    a=cal.offline_calibration(d[:n],t[:n])
    valid=a is not None and np.array_equal(cal.independent_scale(d[:n],t[:n],a['t_cal_seconds']),a['scale'])
    ok=bool(valid and all(counts[i]['eligible']>=300 and counts[i]['sources']>=100 for i in [1,2]) and min(early.sum(),(~early).sum())>=100)
    for k,name,end in [(1,'dev',v),(2,'sealed_test',len(t))]:
        root=O/name;root.mkdir()
        np.savez_compressed(root/'events.npz',src=s[:end],dst=d[:end],ts=t[:end])
        np.savez_compressed(root/'candidates.npz',q=sets[k][0],cand=sets[k][1])
    rec=dict(status='PASS' if ok else 'ADEQUACY_STOP',dataset=ext,index=5,protocol=protocol,raw=sha(gz),nodes=nn,rows=len(vals),unique_times=len(np.unique(t)),removed_loops=loops,split_counts=[n,v-n,len(t)-v],early_val=int(early.sum()),late_val=int((~early).sum()),coverage=counts,calibration=a,independent_scale_exact=bool(valid),test_scores=False,program=sha(DIR/'ext.py'),runtime=runtime(),files={str(p.relative_to(O)):sha(p) for p in O.rglob('*.npz')})
    recheck();dump(O/'input.json',rec);log('ADMISSION',rec);req(ok,'external gate')
def data_ext(test=False):
    root=extroot/'input'
    m=read(root/'input.json')
    req(m['status']=='PASS' and m['protocol']==protocol and m['dataset']==ext and not m['test_scores'],'gate')
    def get(k,file,fields):
        rel=k+'/'+file+'.npz'
        with np.load(pin(root/rel,m['files'][rel]),allow_pickle=False) as f:return tuple(f[x] for x in fields)
    k='sealed_test' if test else 'dev'
    s,d,t=get(k,'events',['src','dst','ts']);q,c=get(k,'candidates',['q','cand'])
    n,v,e=map(int,np.cumsum(m['split_counts']))
    if test:
        req(all(np.array_equal(x[:v],y) for x,y in zip([s,d,t],get('dev','events',['src','dst','ts']))),'prefix')
        vq,vc=get('dev','candidates',['q','cand'])
    else:req(not (root/'sealed_test').exists(),'sealed directory')
    def cf(label):
        if label=='validation':return (vq,vc) if test else (q,c)
        req(test and label=='test','blocked');return q,c
    data=SimpleNamespace(src=s,dst=d,ts=t,train_end=n,val_end=v,test_end=e,node=np.zeros((m['nodes']+1,172),np.float32),edge=np.zeros((e+1,1),np.float32),candidates_for=cf)
    return m,data,q,c
def adapter(fn,sub):
    x=inspect.getsource(fn)
    for old,new in sub:
        req(old in x,old);x=x.replace(old,new)
    ns=fn.__globals__.copy()
    exec(compile(x,'cpu_device_dispatch','exec'),ns)
    return ns[fn.__name__]
def init(data,seed,m):
    import torch
    req(not torch.cuda.is_available() and torch.cuda.device_count()==0 and str(torch.__version__)=='2.6.0+cu124','CPU runtime')
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    for f,h in r10.ENGINE.items():
        pin(P('/r6')/f,'77ffce66524a4e67143db15568baca335733b42a669468bf43cf54f8f9e2a5ba' if f.endswith('samplers.py') else h)
    import r6_wiki_control_train as eng,r6_wiki_control_samplers as sam
    TGN=eng.reference(P('/tgn'))
    parent=cal.make_causal_sampler(r10.sampler_class(sam))
    calls=[]
    class Checked(parent):
        def move_clock(self,i):
            before=self.calibrated_at
            super().move_clock(i)
            if before is None and self.calibrated_at is not None:
                a=m['calibration']
                req(self.calibrated_at==a['t_cal_seconds'] and i==self.head==a['strict_past_events'] and self.calibration_targets==a['strict_past_targets'] and np.array_equal(self.scale,a['scale']),'online gate')
                calls.append(self.calibrated_at)
    eng.Samplers=Checked
    train=adapter(eng.train,[('torch.cuda.reset_peak_memory_stats(model.device)','pass'),('torch.cuda.synchronize(model.device)','pass'),('torch.cuda.max_memory_allocated(model.device)','None')])
    new=adapter(r10.model_new,[("torch.device('cuda:0')","torch.device('cpu')")])
    replay=adapter(r10.replay,[('torch.cuda.synchronize();','')])
    model,graph=new(torch,eng,sam,TGN,data,seed)
    return torch,eng,model,graph,replay,train,calls
def neural(seed,pilot):
    m,data,q,c=data_ext()
    torch,eng,model,graph,replay,train,calls=init(data,seed,m)
    info=dict(dataset=ext,seed=seed,config=eng.CONFIG,protocol=protocol,device='cpu',torch=str(torch.__version__),input=sha(extroot/'input/input.json'),engine=sha(DIR/'ext.py'),pilot=pilot,method='fixed_50pct')
    if not pilot:
        pr=read(extroot/'pilot/receipt.json');req(pr['status']=='PASS' and pr['info']==dict(info,seed=0,pilot=True),'pilot')
    rec=train(model,graph,data,O,'fixed_50pct',seed,info,pilot_batches=20 if pilot else None)
    if pilot:
        req(rec['status']=='PILOT_ONLY' and rec['batches']==20,'pilot')
        dump(O/'receipt.json',dict(status='PASS',info=info,pilot=rec,calibrated_epochs=len(calls),runtime=runtime(),test_mounted=False))
        log('PILOT_PASS',rec);return
    epochs=rec['epochs']
    req(rec['status']=='FIT_AND_VALIDATION_COMPLETE' and all(x['positive_count']==data.train_end and x['loss_negative_slots']==8*(data.train_end-x['zero_risk_positives']) for x in epochs) and len(calls)==len(epochs),'budget')
    best=max(epochs,key=lambda x:(x['selection_mrr'][1],x['selection_mrr'][0],-x['epoch']))
    req(rec['best_epoch']==best['epoch'] and len(epochs)==min(50,6+rec['best_epoch']),'epoch')
    ck=torch.load(pin(O/'best.pt',rec['checkpoint_sha256']),map_location='cpu',weights_only=True)
    req(ck['identity']==info,'checkpoint')
    model.load_state_dict(ck['model']);model.memory.restore_memory(ck['train_end_memory'])
    vq,z,sec=replay(torch,eng,model,graph,data,'validation')
    with np.load(pin(O/'validation_ranks.npz',rec['validation_rank_sha256']),allow_pickle=False) as a:
        req(np.array_equal(q,vq) and np.array_equal(a['event_index'],vq) and np.array_equal(a['ranks'],r10.ranks(z)),'full validation')
    np.savez_compressed(O/'validation.npz',q=q,z=z)
    recheck();dump(O/'receipt.json',dict(status='PASS',info=info,epochs=len(epochs),calibrated_epochs=len(calls),best_epoch=rec['best_epoch'],fit=sha(O/'fit_receipt.json'),checkpoint=rec['checkpoint_sha256'],ranks=rec['validation_rank_sha256'],logits=sha(O/'validation.npz'),validation_exact=True,validation_seconds=sec,runtime=runtime(),test_mounted=False))
    log('FIT_VALIDATION_PASS',seed,len(epochs),rec['best_epoch'])
if __name__=='__main__':
    if sys.argv[1]=='admit':admission()
    elif sys.argv[1] in ('pilot','fit'):neural(int(sys.argv[2]),sys.argv[1]=='pilot')
    else:raise ValueError('dispatch')
