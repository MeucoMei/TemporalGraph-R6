"""Fixed readouts, conditional on archived scores. Run in sealed CPU environment."""
import sys
if sys.argv[1]=='email-dnc':
    from read_ext import *
    import read_ext as module
else:
    from read3 import *
    import read3 as module
    if sys.argv[1]==ext:import read_ext as module
ds=sys.argv[1]
fam='new' if ds==ext else 'old'
lock,cf=module.collect(fam)
lp=pin('/pub/lock-'+fam+'.json',{'old':'4e1181c957e5c6cfbb5d2115262c1e0ca485edc05ef48a9fa0983c0002a9b974','new':'fde001098cf1b45cfc3e5a40171bc86418d965e32c98ef5942f9a917ab389040' if ds=='email-dnc' else 'b4dee79661d251ee78e2ce9c18326b6e7f72c007e3a602ed9660431515840ac9'}[fam])
req(lock==read(lp),'lock')
root=P('/saved')/ds
rec=read('/pub/test-'+ds+'.json')
req(rec==read(root/'receipt.json') and rec['lock']==sha(lp) and rec['status']=='PASS','receipt')
if fam=='old':
    for (part,a,j),b in verify_old(ds).items():cf[ds,part,a,j]=b
if fam=='new':
    m,data,q,c=data_ext(True)
    s,d,t,v,e=data.src,data.dst,data.ts,data.val_end,data.test_end
    zs=[]
    for j in range(3):
        info=rec['exports'][j]
        with np.load(pin(root/f'test{j}_PRIVATE.npz',info['archive']),allow_pickle=False) as f:
            req(info['seed']==j and np.array_equal(q,f['q']) and np.array_equal(r10.ranks(f['z']),f['ranks']),'logits')
            zs.append(f['z'])
else:
    m,s,d,t,q,c,n,v,e=load_data(ds,True)
    zs=[getz(ds,j,q,'test') for j in range(3)]
req(datahash(c)==rec['candidates'] and datahash(q)==rec['query_hash'],'candidates')
with np.load(pin(root/'paired_PRIVATE.npz',rec['paired']),allow_pickle=False) as f:
    A={k:f[k] for k in f.files}
for k,arr in [('q',q),('src',s[q]),('dst',d[q]),('block',np.minimum(11,np.floor(12*(t[q]-t[v])/(t[-1]-t[v]+1)).astype(int)))]:req(np.array_equal(A[k],arr),k)
def rank(z):
    return 1+(z[...,1:]>z[...,:1]).sum(-1)+.5*(z[...,1:]==z[...,:1]).sum(-1)
def emit(k,x):
    req(np.isfinite(x).all(),k);extra[k]=x
extra={};errors=[];matched=0
if fam=='old':
    audit=read(pin('/baselines/all_tests_verified.json','8a0bcc6f072aadfab20a9086043a9c21be83160c22b2b22942d6ba4c8ba4aa91'))
    for b in ['base3','ppr','dygformer']:
        home=P('/baselines')/ds/b
        rb=read(pin(home/'receipt.json',audit['receipts'][ds+'/'+b]))
        req(rb['status']=='LOCKED_TEST_COMPLETE' and rb['dataset']==ds and rb['method']==b and not rb['selection_uses_test'],'baseline')
        for k,h in rb['input_hashes'].items():pin(I/ds/k,h)
        rr=[]
        for j,z in enumerate(rb['rank_files']):
            with np.load(pin(home/z['path'],z['sha256']),allow_pickle=False) as f:
                req(np.array_equal(q,f['event_index']),'baseline order')
                r0=f['ranks'];req(r0.shape==(len(q),2) and np.all((r0>=1)&(r0<=101)),'baseline ranks')
                h=rb['test_results'][j]
                req(h['seed']==(j if b=='dygformer' else None),'seed')
                z0=1/r0.astype('f8');req(np.allclose(z0.mean(0),h['metrics']['mrr'],atol=1e-10,rtol=0),'baseline mrr')
                rr.append(z0)
        req(len(rr)==(3 if b=='dygformer' else 1),'count')
        emit(b,np.broadcast_to(np.stack(rr),(3,len(q),2)))
def scores(a,stage,j,X,r,V,Z,coef=None):
    f=matrix(a,X,r,V,None if j<0 else Z[j])
    return np.einsum('qpkf,f->qpk',f.astype('f8',copy=False),cf[ds,stage,a,j] if coef is None else coef,optimize=True)
def bounds(z,w,V):
    # twice the half-rank increments when each alternative switches from 0 to 1
    y=z[...,:1]+w*V[...,:1]
    def h(x):return 2*(x>y).astype('i1')+(x==y)
    u=h(z[...,1:]);a=h(z[...,1:]+w)-u
    mask=V[...,1:].astype(bool);k=mask.sum(-1)
    r0=2+u.sum(-1);actual=r0+(a*mask).sum(-1)
    def smallest(a):
        l=(a==-2).sum(-1);m=(a==-1).sum(-1)
        return -2*np.minimum(l,k)-np.minimum(m,np.maximum(0,k-l))+np.maximum(0,k-100+(a>0).sum(-1))+np.maximum(0,k-100+(a==2).sum(-1))
    best=r0+smallest(a);worst=r0-smallest(-a)
    inc=np.maximum(0,np.where(mask,-5,a).max(-1)-np.where(mask,a,5).min(-1))
    dec=np.maximum(0,np.where(mask,a,-5).max(-1)-np.where(mask,5,a).min(-1))
    req(np.all((best<=actual-dec)&(actual+inc<=worst)&(best>=2)&(worst<=202)),'attainable')
    return 2/actual,2/worst,2/best,2/(actual+inc),2/(actual-dec)
log('INPUT_VERIFIED',ds,len(q),runtime())
X,H,r=history(s,d,t,q,c);del H
V=reverse(s,d,t,q,c)
req(datahash(V)==rec['reverse_mask'] and np.array_equal(A['reverse'],V[:,0,0]) and np.array_equal(V[:,0,0],V[:,1,0]),'reverse')
emit('cell',(2*V[:,:,0].astype('i1')+V[:,:,1:].any(-1)))
for j in range(3):
    req(np.array_equal(1/rank(zs[j]),A['A'][j]),'A')
for a,z in [('Reverse',V),('Recency',r)]:req(np.all(A[a]==1/rank(z)),a)
for part in stages:
    for a in ('DR','H_DR'):
        store=[]
        for j in ([-1] if a.startswith('H') else range(3)):
            b=cf[ds,part,a+'V',j];w=b[-1]
            z=scores(a,part,j,X,r,V,zs)
            f00=1/rank(z);f01=1/rank(z+w*V);del z
            full=1/rank(scores(a+'V',part,j,X,r,V,zs))
            req(np.array_equal(f00,A[part+'_'+a][max(0,j)]) and np.array_equal(full,A[part+'_'+a+'V'][max(0,j)]),'endpoint '+a)
            matched+=full.size*2
            if j<0:req(np.all(A[part+'_'+a]==f00) and np.all(A[part+'_'+a+'V']==full),'history broadcast')
            z=scores(a,part,j,X,r,V,zs,b[:-1])
            f10=1/rank(z)
            f11,lo,hi,sl,sh=bounds(z,w,V)
            req(np.array_equal(f11,1/rank(z+w*V)),'crossings')
            del z
            errors.append([part,a,j,int(np.sum(full!=f11)),float(np.max(abs(full-f11))),int(np.sign(w))])
            explicit=(f01-f00+f11-f10)*.5;refit=(f10-f00+f11-f01)*.5
            req(np.max(abs(explicit+refit+full-f11-(full-f00)))<1e-12,'path')
            store.append(np.stack([full-f00,explicit,refit,full-f11,f01-f00,f11-f10,lo-f10,hi-f10,hi-lo,sh-sl,(hi>lo).astype(float),f11-f10-f01+f00],-1))
        emit(part+'_'+('K' if a.startswith('H') else 'J'),np.broadcast_to(np.stack(store),(3,len(q),2,12)))
log('ENDPOINT_PARITY',matched,ds,runtime())
del X,r,V,zs,c
if fam=='new':
    def grab(n,keys):
        with np.load(pin(extroot/'input'/n,m['files'][n]),allow_pickle=False) as f:return [f[k] for k in keys]
    q,c=grab('dev/candidates.npz',['q','cand'])
    zs=[]
    for j in range(3):
        h,qv,z=check_ext(j);req(np.array_equal(qv,q),'qval');zs.append(z)
    s,d,t=s[:v],d[:v],t[:v]
else:
    m,s,d,t,q,c,n,v,e=load_data(ds)
    zs=[getz(ds,j,q,'validation') for j in range(3)]
X,H,r=history(s,d,t,q,c);del H
V=reverse(s,d,t,q,c);sel=t[q]>=t[q[len(q)//2]]
req(sel.sum()==m['late_val'],'late')
emit('valcell',2*V[sel,:,0].astype('i1')+V[sel,:,1:].any(-1))
for a in ('DR','H_DR'):
    def rr(arm):
        return np.mean([1/rank(scores(arm,'early',j,X,r,V,zs))[sel] for j in ([-1] if a.startswith('H') else range(3))],0)
    emit('val'+('K' if a.startswith('H') else 'J'),rr(a+'V')-rr(a))
recheck()
np.savez(O/'private.npz',**A,**extra)
dump(O/'receipt.json',dict(site=ds,lock=sha(lp),protocol=sha('/study/protocol.md'),input=rec['paired'],queries=len(A['q']),parity_values=matched,rounding_and_sign=errors,checks=len(checked),output=sha(O/'private.npz'),runtime=runtime()))
log('PASS',ds,runtime())
