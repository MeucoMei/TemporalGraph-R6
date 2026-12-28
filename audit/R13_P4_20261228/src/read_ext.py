"""Common receipt-time and reverse-contact controls. Never update old coefficients."""
from ext import *
from core import score as score_metrics
import score as p2
pin(W/'score.py','11382976d1762a63fc8e3003cc2b4341ebdc3b67af78f1b1c1b5dfda1a6d5c1d')
pin(W/'lock.sha256','7db73e9c5529be28984a64b4e44a756e114a2101af4648309c198e44c3221238')
p2lock='4b7c8e9906f2f1f0432ec864d501bd38baa28e6bce6a375118a514ec59d6bd08'
p2proof=['b61d6ae02044959686b94289e3cc30d0ead5efd8150767d9caa881562779ae7d','056f5afdb49f54c4bd5df35ceb575ad10d8615454c91984600b056e2d38b6758']
stages=['early','late']
groups={'old':sites,'new':[ext]}
def code():
    return {x:sha(DIR/x) for x in ('read_ext.py','ext.py','protocol.md','base.sh','read_ext.sh')}
def grid(ds):
    for part in stages:
        for suf in (['','V'] if ds==ext else ['V']):
            for a in newarms:
                for j in ([-1] if a.startswith('H_') else range(3)):yield part,a+suf,j
def reverse(s,d,t,q,c):
    # Compare earliest reverse event with the query time. Missing pairs and ties are zero.
    mult=max(int(s.max()),int(d.max()))+1
    distinct,ix=np.unique(s.astype(np.int64)*mult+d,return_index=True)
    ans=np.empty((len(q),2,101),np.bool_)
    for b in range(0,len(q),1800):
        sl=slice(b,b+1800);i=q[sl]
        ids=np.concatenate([np.broadcast_to(d[i,None,None],(len(i),2,1)),c[sl]],axis=2)
        keys=ids.astype(np.int64)*mult+s[i,None,None]
        loc=np.minimum(np.searchsorted(distinct,keys),len(ix)-1)
        ans[sl]=(distinct[loc]==keys)&(t[ix[loc]]<t[i,None,None])
    req(np.array_equal(ans[:,0,0],ans[:,1,0]),'reverse consistency')
    # Independent timestamp sweep with an unordered set of past ordered pairs.
    past=set();start=0
    for j,i in enumerate(q):
        while start<len(t) and t[start]<t[i]:
            past.add(int(s[start])*mult+int(d[start]));start+=1
        keys=np.r_[d[i],c[j].ravel()].astype('i8')*mult+s[i]
        bits=np.fromiter((int(z) in past for z in keys),dtype=bool,count=201)
        req(bits[0]==ans[j,0,0] and np.array_equal(bits[1:],ans[j,:,1:].ravel()),'reverse parity')
    return ans
def matrix(a,x,r,v,z):
    base=design(a.removesuffix('V'),x,r,z)
    return np.concatenate([base,v[...,None]],axis=-1) if a.endswith('V') else base
def verify_old(ds):
    pin(L/'readout_lock.json',p2lock);existing(ds)
    return p2.protected(ds)
def check_ext(j):
    path=extroot/f'seed{j}'
    r=read(path/'receipt.json')
    req(r['status']=='PASS' and r['validation_exact'] and r['info']['protocol']==protocol and r['info']['engine']==sha(DIR/'ext.py') and r['info']['seed']==j and not r['test_mounted'] and r['info']['input']==sha(extroot/'input/input.json'),'ext seed')
    for k,f in [('fit','fit_receipt.json'),('checkpoint','best.pt'),('ranks','validation_ranks.npz'),('logits','validation.npz')]:pin(path/f,r[k])
    with np.load(path/'validation.npz',allow_pickle=False) as a,np.load(path/'validation_ranks.npz',allow_pickle=False) as b:
        req(np.array_equal(a['q'],b['event_index']) and np.array_equal(r10.ranks(a['z']),b['ranks']),'validation parity')
        return r,a['q'],a['z']
def dev(ds):
    if ds==ext:
        m,data,q,c=data_ext()
        s,d,t=data.src,data.dst,data.ts
        zs=[]
        for j in range(3):
            h,qv,z=check_ext(j);req(np.array_equal(qv,q),'q');zs.append(z)
        parent=[sha(extroot/f'seed{j}/receipt.json') for j in range(3)]
    else:
        m,s,d,t,q,c,n,v,e=load_data(ds)
        verify_old(ds)
        zs=[getz(ds,j,q,'validation') for j in range(3)]
        parent=[manifest[ds+f'/seed{j}/validation_logits_PRIVATE.npz'] for j in range(3)]
    X,H,r=history(s,d,t,q,c);V=reverse(s,d,t,q,c)
    early=t[q]<t[q[len(q)//2]];req(early.sum()==m['early_val'] and (~early).sum()==m['late_val'],'split')
    log('DEV_INPUT_PASS',ds,len(q),early.sum(),runtime())
    records=[]
    for part,a,j in grid(ds):
        use=early if part=='early' else ~early
        beg=time.monotonic()
        x=matrix(a,X[use,0],r[use,0],V[use,0],None if j<0 else zs[j][use,0])
        b,fr=(histfit if j<0 else fitread)(x)
        req(fr['converged'] and np.isfinite(b).all() and np.isfinite(fr['objective']) and (j<0 or b[0]>0),'convergence '+fr['message'])
        f=part+'_'+a+'_'+str(j)+'.json'
        dump(O/f,fr)
        records.append(dict(stage=part,arm=a,seed=j,queries=len(x),dimensions=len(b),iterations=fr['iterations'],seconds=time.monotonic()-beg,objective=fr['objective'],file=f,sha256=sha(O/f),converged=True))
        log('READOUT_OK',ds,part,a,j,len(records))
        del x
    recheck()
    dump(O/'fits.json',dict(status='PASS',dataset=ds,protocol=protocol,code=code(),parent=parent,legacy_lock=p2lock if ds!=ext else None,input=m['files'],validation_q=datahash(q),validation_reverse=datahash(V),reverse_strict_sweep_exact=True,original_validation_ranks_exact=3,cutoff=t[q[len(q)//2]],rows=records,test_mounted=False,timing=runtime()))
def collect(family):
    fits={};bound={}
    for ds in groups[family]:
        root=P('/fits')/ds;x=read(root/'fits.json')
        req(x['status']=='PASS' and x['dataset']==ds and x['protocol']==protocol and x['code']==code() and not x['test_mounted'],'source')
        req([(z['stage'],z['arm'],z['seed']) for z in x['rows']]==list(grid(ds)),'coverage')
        bound[ds]=sha(root/'fits.json')
        for z in x['rows']:
            h=read(pin(root/z['file'],z['sha256']));b=np.array(h['coefficients'])
            req(h['converged'] and np.isfinite(b).all() and len(b)==z['dimensions'],'coefficients')
            fits[ds,z['stage'],z['arm'],z['seed']]=b
    req(len(fits)==32,'family size')
    return dict(status='P4_LOCKED',protocol=protocol,code=code(),family=family,entries=bound,fits=len(fits),selection_uses_test=False),fits
def lock(family):
    obj,_=collect(family);recheck()
    dump(O/'lock.json',obj)
    log('LOCKED',family,sha(O/'lock.json'))
def test_ext(x):
    # Pre-test CPU runtime correction. Preserve the pinned neural device adapter.
    init_once=adapter(init,[("torch.set_num_interop_threads(1)","torch.set_num_interop_threads(1) if torch.get_num_interop_threads()!=1 else None")])
    m,data,q,c=data_ext(True)
    req(x['input']==m['files'],'candidate manifest')
    vq,_=data.candidates_for('validation');req(datahash(vq)==x['validation_q'],'validation identity')
    zs=[];exports=[]
    for j in range(3):
        root=extroot/f'seed{j}'
        pin(root/'receipt.json',x['parent'][j]);h,qv,z=check_ext(j)
        torch,eng,model,g,replay,_,_=init_once(data,j,m)
        ck=torch.load(root/'best.pt',map_location='cpu',weights_only=True)
        req(ck['identity']==h['info'],'identity')
        model.load_state_dict(ck['model']);model.memory.restore_memory(ck['train_end_memory'])
        q2,z2,vs=replay(torch,eng,model,g,data,'validation')
        req(np.array_equal(vq,q2) and np.array_equal(q2,qv) and np.array_equal(r10.ranks(z2),r10.ranks(z)),'locked validation')
        qt,zt,sec=replay(torch,eng,model,g,data,'test')
        req(np.array_equal(q,qt),'test q')
        fn=O/f'test{j}_PRIVATE.npz';np.savez_compressed(fn,z=zt,q=q,ranks=r10.ranks(zt))
        zs.append(zt);exports.append(dict(seed=j,validation_seconds=vs,validation_exact=True,test_seconds=sec,archive=sha(fn)))
        log('TEST_EXPORT',ext,j,len(q))
    return data.src,data.dst,data.ts,q,c,data.val_end,zs,exports
def test(ds):
    family='new' if ds==ext else 'old'
    frozen,coef=collect(family)
    req(read('/lock.json')==frozen,'lock')
    x=read(P('/fits')/ds/'fits.json')
    if ds==ext:
        s,d,t,q,c,v,zs,exports=test_ext(x)
        original={}
    else:
        old=verify_old(ds)
        m,s,d,t,q,c,n,v,e=load_data(ds,True)
        req(m['files']==x['input'] and x['legacy_lock']==p2lock,'old manifest')
        zs=[getz(ds,j,q,'test') for j in range(3)]
        for part in stages:
            for a in newarms:
                for j in ([-1] if a.startswith('H_') else range(3)):coef[ds,part,a,j]=old[part,a,j]
        ref=read(pin(P('/parent/receipt.json'),p2proof[sites.index(ds)]))
        req(ref['lock']==p2lock and ref['dataset']==ds and ref['status']=='PASS','parent')
        with np.load(pin(P('/parent/paired_PRIVATE.npz'),ref['scores_hash']),allow_pickle=False) as data:
            original={k:data[k] for k in data.files if k in ['src','dst','reverse','A','Recency','Reverse'] or any(k==h+'_'+a for h in stages for a in newarms)}
        req(np.array_equal(original['src'],s[q]) and np.array_equal(original['dst'],d[q]),'ids')
        exports=[]
    X,H,r=history(s,d,t,q,c);V=reverse(s,d,t,q,c)
    if original:req(np.array_equal(original['reverse'],V[:,0,0]),'P2 reverse vector')
    log('FEATURES_TEST_PASS',ds,len(q))
    metrics=[];rr={};parity={}
    def record(part,a,j,sc):
        rank,b=score_metrics(sc)
        req(np.isfinite(sc).all() and np.isfinite(b).all(),'scoring')
        key=a if part=='reference' else part+'_'+a
        if key not in rr:rr[key]=np.full((3,len(q),2),np.nan)
        if j<0:rr[key][:]=b[...,0]
        else:rr[key][j]=b[...,0]
        if key in original:
            gap=float(np.max(np.abs(b[...,0]-original[key][max(j,0)])))
            req(gap==0,'P2 reciprocal rank mismatch '+key)
            parity[key]=max(parity.get(key,0),gap)
        for p,pool in enumerate(pools):
            metrics.append(dict(dataset=ds,stage=part,arm=a,seed=j,pool=pool,queries=len(q),mrr=b[:,p,0].mean(),hits1=(rank[:,p]<=1).mean(),hits3=(rank[:,p]<=3).mean(),hits10=(rank[:,p]<=10).mean(),auc=b[:,p,1].mean(),nll=b[:,p,2].mean()))
    for j,z in enumerate(zs):record('reference','A',j,z)
    record('reference','Recency',-1,r);record('reference','Reverse',-1,V.astype(float))
    for add in [False,True]:
        if add and original:req(len(parity)==11,'parity count')
        for (site,part,a,j),b in coef.items():
            if ds!=site or a.endswith('V')!=add:continue
            f=matrix(a,X,r,V,None if j<0 else zs[j])
            sc=np.einsum('qpkf,f->qpk',f.astype('f8',copy=False),b,optimize=True)
            del f
            record(part,a,j,sc);del sc
    req(len(metrics)==74 and len(rr)==19 and all(np.isfinite(a).all() for a in rr.values()),'all scores')
    bl=np.minimum(11,np.floor(12*(t[q]-t[v])/(t[-1]-t[v]+1)).astype(int))
    fn=O/'paired_PRIVATE.npz'
    np.savez(fn,**rr,q=q,src=s[q],dst=d[q],block=bl,reverse=V[:,0,0])
    csvout(O/'metrics.csv',metrics)
    recheck()
    dump(O/'receipt.json',dict(status='PASS',protocol=protocol,lock=sha(P('/lock.json')),dataset=ds,test_queries=len(q),query_hash=datahash(q),candidates=datahash(c),reverse_mask=datahash(V),reverse_exact=True,reverse_positive=int(V[:,0,0].sum()),reverse_negative=V[:,:,1:].sum((0,2)),exports=exports,parent_max_rr_error=parity,paired=sha(fn),metrics=sha(O/'metrics.csv'),runtime=runtime()))
    log('SCORED',ds,len(metrics))
if __name__=='__main__':
    action,dataset=sys.argv[1:]
    if action!='test':req(not list(A.rglob('test*')) and not list(I.rglob('sealed_test')) and not list(extroot.rglob('sealed_test')) and not P('/parent').exists(),'mounted test')
    if action=='fit':dev(dataset)
    elif action=='lock':lock(dataset)
    elif action=='test':test(dataset)
    else:raise ValueError(action)
