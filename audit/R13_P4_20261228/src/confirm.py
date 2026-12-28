"""Verify registered identities and original reciprocal ranks before additional statistics."""
from read_ext import *
import read_ext as ex
from directional import analyze
out1=[];out2=[];out3=[]
def scan(ds,family):
    lock,cf=ex.collect(family)
    lp=P('/pub/lock-new.json')
    req(lock==read(lp),'lock')
    proof=read('/pub/new/audit.json')
    req(proof['status']=='ANALYSIS_COMPLETE' and proof['validation_lock']==sha(lp) and proof['protocol']==protocol,'review')
    for key,value in proof['results'].items():pin('/pub/new/'+key,value)
    root=P('/saved')/ds
    rec=read('/pub/test-'+ds+'.json')
    req(rec==read(root/'receipt.json') and rec['lock']==sha(lp) and rec['status']=='PASS','receipt')
    if family=='new':
        m,data,q,c=data_ext(True)
        s,d,t,v,e=data.src,data.dst,data.ts,data.val_end,data.test_end
        zs=[]
        for j in range(3):
            info=rec['exports'][j]
            with np.load(pin(root/f'test{j}_PRIVATE.npz',info['archive']),allow_pickle=False) as f:
                req(info['seed']==j and np.array_equal(q,f['q']) and np.array_equal(r10.ranks(f['z']),f['ranks']),'logits')
                zs.append(f['z'])
    req(datahash(c)==rec['candidates'] and datahash(q)==rec['query_hash'],'candidates')
    X,H,r=history(s,d,t,q,c);V=reverse(s,d,t,q,c)
    req(datahash(V)==rec['reverse_mask'],'mask')
    with np.load(pin(root/'paired_PRIVATE.npz',rec['paired']),allow_pickle=False) as f:
        for name,arr in [('q',q),('src',s[q]),('dst',d[q]),('reverse',V[:,0,0])]:req(np.array_equal(f[name],arr),name)
        A={k:f[k] for k in f.files}
    start=np.full(len(q),-1,dtype='i8');spans=[]
    for sl in p2.ranges(t,v,e,200):
        lo,hi=sl.start,sl.stop
        req(t[lo-1]<t[lo] and (hi==e or t[hi-1]<t[hi]),'time')
        left,right=np.searchsorted(q,[lo,hi])
        start[left:right]=lo;spans.append(float(t[hi-1]-t[lo]))
    req(np.all(start>=v),'coverage')
    stale=H[:,0,0,3]>=t[start]
    harm=np.r_[0.,np.cumsum(1/np.arange(1.,102.))]
    arms=['DR','H_DR','DRV','H_DRV']
    for part in stages:
        M={}
        for a in arms:
            K=part+'_'+a
            for j in ([-1] if a.startswith('H_') else range(3)):
                f=matrix(a,X,r,V,None if j<0 else zs[j])
                sc=np.einsum('qpkf,f->qpk',f.astype('f8',copy=False),cf[ds,part,a,j],optimize=True)
                del f
                gt=(sc[...,1:]>sc[...,:1]).sum(-1)
                eq=(sc[...,1:]==sc[...,:1]).sum(-1)
                rr=1/(1+gt+.5*eq)
                req(np.isfinite(sc).all() and np.array_equal(rr,A[K][max(j,0)]),'parity '+K)
                if j<0:req(np.array_equal(A[K],np.broadcast_to(rr,A[K].shape)),'hist')
                del sc
                rand=np.where(eq>0,(harm[gt+eq+1]-harm[gt])/(1+eq),rr)
                for p,pool in enumerate(pools):
                    u=eq[:,p]>0
                    out1.append(dict(dataset=ds,stage=part,pool=pool,arm=a,seed=j,n=len(q),tied=int(u.sum()),top_tied=int((u&(gt[:,p]==0)).sum()),mean_set=float(1+eq[u,p].mean()) if u.any() else 0,max_set=int(eq[:,p].max()+1),mid_mrr=rr[:,p].mean(),random_mrr=rand[:,p].mean()))
            M[a]=A[K].mean(axis=0)
        effects=dict(G0=M['DR']-M['H_DR'],GV=M['DRV']-M['H_DRV'],J=M['DRV']-M['DR'],K=M['H_DRV']-M['H_DR'])
        for p,pool in enumerate(pools):
            for pos in (0,1):
                for alt in (0,1):
                    mask=(V[:,p,0]==pos)&(V[:,p,1:].any(axis=1)==alt)
                    item=dict(dataset=ds,stage=part,pool=pool,recipient=pos,alternative=alt,n=int(mask.sum()),total=len(q))
                    for key,y in effects.items():
                        item[key]=y[mask,p].mean() if mask.any() else ''
                        item[key+'_weighted']=y[mask,p].sum()/len(q)
                    out2.append(item)
            for flag in (0,1):
                mask=stale==flag
                out3.append(dict(dataset=ds,stage=part,pool=pool,batches=len(spans),median_seconds=np.median(spans),max_seconds=max(spans),prior_receipt_in_batch=flag,n=int(mask.sum()),total=len(q),GV=effects['GV'][mask,p].mean() if mask.any() else ''))
        print('PARITY',ds,part,len(q),len(q)*16)
    req(np.array_equal(A['block'],np.minimum(11,np.floor(12*(t[q]-t[v])/(t[-1]-t[v]+1)).astype(int))),'blocks')
    cond,contr,omit,decision=analyze(A,V)
    for item in rows(P('/pub/new/sensitivity.csv')):
        if item['stage']=='late_minus_early' or item['pair'] not in ('DRV-DR','DR-H_DR','DRV-H_DRV'):continue
        k={'DRV-DR':'J','DR-H_DR':'G0','DRV-H_DRV':'GV'}[item['pair']]
        r,=[r for r in cond if r['group']=='all' and r['contrast']==k and r['pool']==item['pool'] and r['stage']==item['stage']]
        req(abs(float(item['raw'])-r['estimate'])<1e-11 and max(abs(np.array(json.loads(item['joint_ci']))-np.array([r['q025'],r['q975']])))<1e-11,'product parity')
    for p in range(2):
        req(np.array_equal(A['Reverse'][0,:,p]==1,V[:,p,0]&~V[:,p,1:].any(1)),'exclusive reverse')
    recheck()
    for data,name in [(out1,'ties'),(out2,'cells'),(out3,'timing'),(cond,'conditional'),(contr,'directions'),(omit,'omissions')]:
        csvout(O/(name+'.csv'),data)
    dump(O/'confirmation.json',dict(status='COMPLETE',protocol=protocol,validation_lock=sha(lp),original_audit=sha(P('/pub/new/audit.json')),paired=rec['paired'],parity_values=len(q)*32,all_original_intervals_checked=12,reverse_hits_exact=True,decision=decision,runtime=runtime(),outputs={p.name:sha(p) for p in O.glob('*.csv')}))
    print('CHECKED',len(checked),len(q),len(contr))
scan(ext,'new')
