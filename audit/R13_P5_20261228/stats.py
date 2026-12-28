"""Registered sensitivity calculations. Requires private.npz from scores.py; writes aggregates only."""
from pathlib import Path
import numpy as np, json,itertools as it,csv,hashlib,datetime,resource,time
begin=time.monotonic()
root=Path('/archive')
out=Path('/out')
sites='sx-askubuntu sx-superuser bitcoin-alpha email-dnc'.split()
pools=['U','M']
methods='A Recency Reverse BR DR BRV DRV H_BR H_DR H_BRV H_DRV'.split()
contrasts={'J':('DRV','DR'),'K':('H_DRV','H_DR'),'GV':('DRV','H_DRV')}
fields='total explicit refit residue first final lowest highest width swap variable interaction'.split()
labels=['00','01','10','11']
def close(a,b):assert np.max(abs(a-b))<1e-11
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rr(f):return json.loads(f.read_bytes())
def path(ds):return root/ds/'private.npz'
def means(x,g):return np.stack([x[g==k].mean(0) for k in range(4)])
def counts(c):return np.bincount(c,minlength=4)
def save(name,l):
 with open(out/(name+'.csv'),'x',newline='') as f:
    w=csv.DictWriter(f,list(l[0]));w.writeheader();w.writerows(l)
def sgn(x):return int(x>1e-12)-int(x< -1e-12)
def avg(x):return np.mean(x,axis=0)
freq=[];info={}
for ds in sites:
 h=rr(path(ds).with_name('receipt.json'))
 assert h['site']==ds and h['output']==sha(path(ds))
 with np.load(path(ds)) as a:
    c=a['cell'];freq.append([counts(col) for col in c.T])
    assert np.all(c[:,0]//2==c[:,1]//2)
 info[ds]=h['output']
N=np.array(freq);assert N.min()>=10
P=N/N.sum(-1,keepdims=True)
Q=avg(P)
rng=np.random.default_rng(13003)
mech=[];pred=[];mix=[];scores=[];pairs=[];fold=[];trans=[];main=[];samples=[];mt=[]
for i,ds in enumerate(sites):
 with np.load(path(ds)) as npz:a={k:npz[k] for k in npz.files}
 print('SITE',ds,len(a['q']),flush=True)
 names=methods+(['ppr','base3','dygformer'] if i<2 else [])
 n=len(names);IJ=list(it.combinations(range(n),2))
 g=a['cell'];ids=[np.unique(a[k],return_inverse=True)[1].ravel() for k in ('src','dst','block')]
 for p,pool in enumerate(pools):
    for lab,q in [('actual',P[i,p]),('main',Q[p]),('equal',np.ones(4)/4)]:
        mix.append(dict(site=ds,pool=pool,reference=lab,ess=1/np.sum(q*q/N[i,p]),max_weight=max(q/P[i,p]),**dict(zip(['p'+s for s in labels],q)),**dict(zip(['n'+s for s in labels],N[i,p]))))
 for part in ['early','late']:
    def val(key):return a[key if key in a else part+'_'+key]
    X=np.stack([val(k) for k in names],axis=-1) # 3 x N x 2 x arms
    assert X.shape==(3,len(g),2,n) and np.all((X>0)&(X<=1))
    Y=avg(X)
    z=np.stack([means(Y[:,p],g[:,p]) for p in range(2)])
    for cc,(f,b) in contrasts.items():
        delta=X[...,names.index(f)]-X[...,names.index(b)]
        if cc in ('J','K'):
            dd=val(cc);close(delta,dd[...,0])
            for p,pool in enumerate(pools):
                cell=g[:,p];d=avg(dd[:,:,p])
                for k,mask in list(zip(labels,[cell==j for j in range(4)]))+[('b0',cell<2),('b1',cell>=2),('all',cell>=0)]:
                    r=avg(d[mask]);close(r[0],r[1]+r[2]+r[3])
                    mech.append(dict(site=ds,fit=part,pool=pool,change=cc,group=k,n=int(mask.sum()),**dict(zip(fields,r))))
                if part=='early':
                    u=a['valcell'][:,p];v=a['val'+cc][:,p]
                    vec=counts(u)
                    target=avg(d)[0];naive=avg(v)
                    adj=P[i,p]@means(v,u) if np.min(vec)>0 else None
                    pred.append(dict(site=ds,pool=pool,change=cc,n=len(v),min_cell=min(vec),test=target,carry=naive,adjusted=adj,carry_error=abs(naive-target),adjusted_error=abs(adj-target) if adj is not None else None,better=int(abs(adj-target)<abs(naive-target)) if adj is not None else None))
        gap=avg(delta);change=gap[:,1]-gap[:,0]
        terms=[]
        for b,u,m in it.product(range(2),repeat=3):
            sel=(g[:,0]==2*b+u)&(g[:,1]==2*b+m)
            if sel.sum()>=10:
                trans.append(dict(site=ds,fit=part,contrast=cc,b=b,aU=u,aM=m,n=int(sel.sum()),mean=avg(change[sel]),contribution=change[sel].sum()/len(g)))
            terms.append(change[sel].sum()/len(g))
        close(sum(terms),avg(change))
        stay=g[:,0]==g[:,1]
        mt.append(dict(site=ds,fit=part,contrast=cc,stay=int(stay.sum()),movers=int((~stay).sum()),same_contribution=change[stay].sum()/len(g),switch_contribution=change[~stay].sum()/len(g),total=avg(change)))
    if part=='early':
        # Same seed and cluster draws for effects and all paired differences
        mechblock=np.concatenate([val(k)[:,:,1,1:3] for k in ('J','K')],axis=-1)
        A=np.concatenate([mechblock,X[:,:,1]],axis=-1)
        cells=[np.where(g[:,1]==k)[0] for k in range(4)]
        mats=[np.ascontiguousarray(A[:,sel,:].transpose(1,0,2).reshape(len(sel),-1)) for sel in cells]
        boot=[]
        for _ in range(125):
            w=np.ones((16,len(g)))
            for ix in ids:w*=rng.exponential(size=(16,int(ix.max())+1))[:,ix]
            s=rng.exponential(size=(16,3));s/=s.sum(1,keepdims=True)
            raw=adj=0
            for k,sel in enumerate(cells):
                x=w[:,sel]
                h=np.einsum('bim,bi->bm',(x@mats[k]).reshape(16,3,-1),s)
                raw+=h;adj+=Q[1,k]*h/x.sum(-1,keepdims=True)
            boot.append(np.stack([raw/w.sum(-1,keepdims=True),adj]))
        raw,adj=np.concatenate(boot,axis=1)
        samples.append(raw[:,:4])
        for cc,k in it.product(('J','K'),('explicit','refit')):
            v,=[m[k] for m in mech if m['site']==ds and m['pool']=='M' and m['fit']==part and m['group']=='all' and m['change']==cc]
            main.append(dict(site=ds,change=cc,term=k,point=v))
    for p,pool in enumerate(pools):
        base=avg(Y[:,p]);close(P[i,p]@z[p],base)
        standard=Q[p]@z[p];equal=avg(z[p])
        for j,key in enumerate(names):
            scores.append(dict(site=ds,fit=part,pool=pool,method=key,raw=base[j],standard=standard[j],equal=equal[j],**dict(zip(['cell'+s for s in labels],z[p,:,j]))))
        for j,k in IJ:
            x=base[j]-base[k];y=standard[j]-standard[k];e=equal[j]-equal[k]
            vert=P[:,p]@(z[p,:,j]-z[p,:,k])
            fractions=[x/(x-h) for h in vert if sgn(x)*sgn(h)==-1]
            r=dict(site=ds,fit=part,pool=pool,left=names[j],right=names[k],raw=x,standard=y,equal=e,flip=int(sgn(x)*sgn(y)==-1),equal_flip=int(sgn(x)*sgn(e)==-1),hull_min=min(vert),hull_max=max(vert),minimum_mix=min(fractions) if fractions else None,raw_lo=None,raw_hi=None,std_lo=None,std_hi=None)
            if part=='early' and p==1:
                for tag,T in [('raw',raw),('std',adj)]:
                    r[tag+'_lo'],r[tag+'_hi']=np.quantile(T[:,4+j]-T[:,4+k],[.025,.975])
            pairs.append(r)
    for j,k in IJ:
        delta=z[:,:,j]-z[:,:,k]
        cm=(P[i,1]-P[i,0])@avg(delta);within=avg(P[i])@(delta[1]-delta[0])
        target=np.diff(avg(Y[:,:,j]-Y[:,:,k]))[0]
        close(cm+within,target)
        fold.append(dict(site=ds,fit=part,left=names[j],right=names[k],M_minus_U=target,composition=cm,within=within))
 del a
T=np.concatenate(samples,axis=1);assert T.shape==(2000,16)
sd=T.std(0,ddof=1);base=np.array([r['point'] for r in main]);active=sd>1e-15
critical=np.quantile(np.max(np.abs((T[:,active]-base[active])/sd[active]),axis=1),.95)
for j,r in enumerate(main):
    l,u=np.quantile(T[:,j],[.025,.975]);r.update(lo=l,hi=u,sd=sd[j],critical=critical,lower=base[j]-critical*sd[j] if active[j] else None,upper=base[j]+critical*sd[j] if active[j] else None)
for k,l in [('mechanism',mech),('transport',pred),('balance',mix),('metrics',scores),('pairs',pairs),('decomposition',fold),('transitions',trans),('same',mt),('simultaneous',main)]:save(k,l)
data=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),inputs=info,seconds=time.monotonic()-begin,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,active=int(active.sum()),pairs=len(pairs),passed_transfer=sum(x['better']==1 for x in pred if x['pool']=='M'),draws=2000,outputs={f.name:sha(f) for f in sorted(out.glob('*.csv'))})
(out/'stats.json').write_text(json.dumps(data,indent=2))
print('PASS',data['seconds'],data['pairs'])
