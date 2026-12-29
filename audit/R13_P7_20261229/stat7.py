"""P7 three-factor reweighting. Entry exposed through gate7.py only."""
from history import *
import csv
methods='base full brm globalmix pop recent path tree plain bprr individual total noRec hybrid'.split()
pairs=[('primary','U','base'),('primary','U','brm'),('primary','all','base')]+[('secondary','U',k) for k in 'tree plain individual total noRec hybrid'.split()]+[('secondary','all',k) for k in ('brm','tree','noRec')]
def save(f,a):
    with (root/f).open('x',encoding='utf8',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(a[0]));w.writeheader();w.writerows(a)
def run():
    t0=stamp();tic=time.perf_counter()
    pin=read(root/'gate7.json')
    assert pin['status']=='PASS' and pin['lock_sha256']==filehash(root/'lock.json')
    R=dict(start=t0,gate=filehash(root/'gate7.json'),code=filehash(Path(__file__)),draws=5000,batch=32,seeds=[27071,27072],sites={})
    metrics=[];rows=[];signs=[];zz=[]
    for site,seed in zip(sites,R['seeds']):
        file=priv/(site+'.npz')
        assert filehash(file)==pin['results'][site]
        with np.load(file,allow_pickle=False) as f:z={k:f[k] for k in f.files}
        u,v,t,U=[z[k] for k in ['u','v','t','U']]
        blk=20*(t-t.min())//(t.max()-t.min()+1)
        ix=[np.unique(g,return_inverse=True)[1] for g in (u,v,blk)]
        R['sites'][site]=dict(input=filehash(file),counts={})
        rng=np.random.Generator(np.random.PCG64(seed));panels=[]
        for name,sel in [('all',np.ones(len(t),bool)),('U',U),('V',~U)]:
            n=int(sel.sum());assert n>0
            R['sites'][site]['counts'][name]=[n,*[len(np.unique(i[sel])) for i in ix]]
            if name!='V':assert n>=300 and len(np.unique(u[sel]))>=100
            for k in methods:
                a=z[k][sel];assert a.shape==(n,4) and np.isfinite(a).all() and a.min()>=-1e-7 and a.max()<=1+1e-7
                assert (np.diff(a[:,1:],axis=1)>=-1e-7).all()
                d,h,g,j=a.mean(0);metrics.append(dict(site=site,group=name,method=k,n=n,mrr=d,hits1=h,hits3=g,hits10=j))
                if k!='bprr':
                    delta=z['bprr'][sel,0]-a[:,0]
                    signs.append(dict(site=site,group=name,ref=k,n=n,up=int(sum(delta>1e-8)),down=int(sum(delta< -1e-8)),same=int(sum(abs(delta)<=1e-8)),positive=np.maximum(delta,0).mean(),negative=np.minimum(delta,0).mean(),change=delta.mean(),worst=delta.min(),best=delta.max()))
            if name=='V':continue
            specs=[p for p in pairs if p[1]==name]
            D=np.stack([z['bprr'][sel,0]-z[k][sel,0] for fam,group,k in specs],axis=1)
            panels.append((sel,specs,D,np.empty((5000,len(specs)))))
        for start in range(0,5000,32):
            b=min(5000-start,32);w=np.ones((b,len(u)))
            for i in ix:w*=rng.exponential(size=(b,int(i.max())+1))[:,i]
            for sel,specs,D,a in panels:
                q=w[:,sel];a[start:start+b]=(q@D)/q.sum(1,keepdims=True)
        for sel,specs,D,a in panels:
            n=len(D)
            for j,(fam,g,k) in enumerate(specs):
                x=D[:,j];o=x.mean();bs=a[:,j]
                if np.ptp(x)==0:o=x[0];bs[:]=o;sd=0.
                else:sd=bs.std(ddof=1)
                dev=np.abs(bs-o)
                assert sd>0 or np.max(dev)==0
                zz.append(dev/sd if sd>0 else np.zeros_like(dev))
                p=(1+int((dev>=abs(o)).sum()))/5001
                lo,hi=np.quantile(bs,[.025,.975]);eq=[]
                for i in ix:
                    vals=i[sel];counts=np.bincount(vals);non=counts>0
                    agg=np.bincount(vals,weights=x)
                    eq.append((agg[non]/counts[non]).mean())
                assert non.sum()>=2
                de=(x.sum()-agg[non])/(n-counts[non])
                rows.append(dict(site=site,family=fam,group=g,left='bprr',right=k,n=n,estimate=o,lo=lo,hi=hi,sd=sd,p=p,p_holm=None,critical=None,lower=None,upper=None,source_equal=eq[0],destination_equal=eq[1],time_equal=eq[2],delete_min=de.min(),delete_max=de.max()))
    for fam,num in [('primary',6),('secondary',18)]:
        ids=sorted([i for i,x in enumerate(rows) if x['family']==fam],key=lambda i:rows[i]['p'])
        assert len(ids)==num
        crit=float(np.quantile(np.max([zz[i] for i in ids],axis=0),.95))
        adj=0.
        for step,i in enumerate(ids):
            z=rows[i];adj=min(1.,max(adj,z['p']*(num-step)))
            lo=z['estimate']-crit*z['sd']
            z.update(dict(p_holm=adj,critical=crit,lower=lo,upper=z['estimate']+crit*z['sd']))
            z['pass']=int(lo>0 and adj<.05)
        R[fam]=dict(critical=crit,passed=sum(rows[i]['pass'] for i in ids),total=num)
    R['rec_features_U_passed']=sum(r['pass'] for r in rows if r['group']=='U' and r['right']=='noRec')
    R['decision']='SUPPORTED' if R['primary']['passed']==6 else 'NOT_CONFIRMED'
    R['independent_reciprocity_gain']=R['decision']=='SUPPORTED' and R['rec_features_U_passed']==2
    for name,table in zip(('metrics','contrasts','changes'),(metrics,rows,signs)):save(name+'.csv',table)
    R.update(end=stamp(),seconds=time.perf_counter()-tic,files={f:filehash(root/f) for f in ['metrics.csv','contrasts.csv','changes.csv']})
    write(root/'stats.json',R)
    print(R['decision'],R['primary'],R['secondary'],flush=True)
