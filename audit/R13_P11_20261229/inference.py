"""Registered product-weight inference. Maximum standardized deviations are taken across sites."""
from evaluate import *
import csv
B=5000
pairs=[('T','C','logp'),('T','S','logp'),('T','C','mrr'),('matched','control','signal'),('C','E','logp'),('C','E','mrr'),('T','S','mrr')]+[('T','C',k) for k in metrics[2:]]
def put(name,rows):
    with (R/(name+'.csv')).open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def diff(d):
    y=d['metrics'];w=d['matched']
    values=[]
    for a,b,k in pairs:
        if a=='matched':values.append(w[:,28])
        else:values.append(y[methods.index(a),:,metrics.index(k)]-y[methods.index(b),:,metrics.index(k)])
    return values
def groups(meta):
    u,v,t=meta.T;block=((t-t.min())*20)//(t.max()-t.min()+1)
    return np.unique(u,return_inverse=True)[1],np.unique(v,return_inverse=True)[1],block
def sensitivity(x,u,v,b):
    if not len(x):return [None]*4
    def eq(k):
        n=np.bincount(k);s=np.bincount(k,weights=x)
        return float((s[n>0]/n[n>0]).mean())
    deletion=[x[b!=i].mean() for i in range(20) if (b!=i).any()]
    return [eq(u),eq(v),float(min(deletion)) if deletion else None,float(max(deletion)) if deletion else None]
def bootstrap(d,si):
    u,v,b=groups(d['meta']);w=d['matched'];i=w[:,0].astype(int)
    ck=np.unique(w[:,1],return_inverse=True)[1]
    x=diff(d);mat=np.stack([xx if j!=3 else np.zeros(len(u)) for j,xx in enumerate(x)]).T
    rng=np.random.default_rng(11301+si)
    ans=np.zeros((B,len(x)))
    for l in range(0,B,32):
        k=min(32,B-l)
        wt=rng.exponential(size=(k,u.max()+1))[:,u]*rng.exponential(size=(k,v.max()+1))[:,v]*rng.exponential(size=(k,20))[:,b]
        a=ans[l:l+k]
        a[:]=(wt@mat)/wt.sum(1,keepdims=True)
        if len(i):
            z=wt[:,i]*rng.exponential(size=(k,ck.max()+1))[:,ck]
            a[:,3]=z@x[3]/z.sum(1)
    return x,ans
def grade(rows,stats):
    decision={};categories=set();veto=[]
    for s,st in stats.items():
        z=[k for k in rows if k['site']==s and k['family']=='primary']
        assert len(z)==4
        reasons=[]
        if sum(k['passed'] for k in z)<4:reasons+=['four_primary']
        for j in (0,2):
            if z[j]['estimate']<.005:reasons.append('minimum_'+z[j]['metric'])
            if z[j]['upper'] is not None and z[j]['upper']<0:veto.append((s,z[j]['metric']))
        if st['sample_fraction']<.95:reasons+=['coverage']
        if st['matches']<200:reasons+=['pairs']
        if st['sources_matched']<100:reasons+=['sources']
        if st['max_smd'] is None or st['max_smd']>.10:reasons+=['balance']
        if not reasons:categories.add('mail' if s in ['w3c','enron'] else s)
        decision[s]=reasons
    return dict(failures=decision,supported_categories=sorted(categories),veto=veto,statistical_gate=bool(len(categories)>=2 and not veto))
def characterize(site,d,st,perf,balance,windows):
    y=d['metrics'];n=y.shape[1]
    for k,x in zip(methods,y):
        perf.append(dict(site=site,model=k,n=n,**dict(zip(metrics,x.mean(axis=0)))))
    w=d['matched'];i=w[:,0].astype(int)
    m,a,b,c,e,j,l=d['terms'].astype('int64').T
    r=a*b/np.maximum(1,m);p=c*e/np.maximum(1,m)
    nonzero=((a>0)&(b>0)&(a<m)&(b<m))|((c>0)&(e>0)&(c<m)&(e<m))
    for k,x in [('mutual',m),('J_recent',j),('null_recent',r),('excess_recent',j-r),('J_prev',l),('null_prev',p),('excess_prev',l-p),('delta_joint',j-l),('delta_excess',j-r-l+p),('placebo',d['signal'][1]),('at_least_two',m>=2),('movable',nonzero)]:
        v=x.reshape(n,20);h=v[:,0]-v[:,1:].mean(axis=1)
        windows.append(dict(site=site,term=k,positive=v[:,0].mean(),other=v[:,1:].mean(),difference=h.mean(),above=int((h>0).sum()),below=int((h<0).sum())))
    smds=[]
    for j,k in enumerate(matched):
        a=w[:,j+2];b=w[:,j+15]
        if not len(i):m1=m2=sd=z=None
        else:
            m1=a.mean();m2=b.mean();sd=math.sqrt((a.var()+b.var())/2)
            z=(m1-m2)/sd if sd else (0. if m1==m2 else None)
            if z is not None:smds.append(abs(z))
        balance.append(dict(site=site,feature=k,pairs=len(i),case=m1,control=m2,sd=sd,smd=z))
    u,v,t=d['meta'].T
    return dict(eligible=st['counts'][2],sample_fraction=n/st['counts'][2],n=n,sources=len(set(u)),targets=len(set(v)),times=len(set(t)),
            m_ge2=int((m[::20]>=2).sum()),movable=int(nonzero[::20].sum()),matches=len(i),sources_matched=len(set(u[i])),targets_matched=len(set(v[i])),
            controls=len(set(w[:,1])),control_reuse_max=max(np.unique(w[:,1],return_counts=True)[1],default=0).item() if len(w) else 0,
            matched_variable=int((abs(w[:,28])>1e-12).sum()),max_smd=max(smds) if len(smds)==13 else None)
def run():
    start=now();tic=time.perf_counter()
    gate=read(R/'gate.json');assert gate['status']=='PASS' and gate['lock']==locked() and gate['hashes']==hashes(gate['hashes'])
    rows=[];perf=[];balance=[];windows=[];summ={};maxima={n:np.zeros(B) for n in ('primary','secondary')}
    for si,site in enumerate(sites):
        d,st=audit(site)
        summ[site]=characterize(site,d,st,perf,balance,windows)
        u,v,b=groups(d['meta']);ix=d['matched'][:,0].astype(int)
        x,boots=bootstrap(d,si)
        for j,(a,c,m) in enumerate(pairs):
            fam='primary' if j<4 else 'secondary'
            sel=ix if j==3 else slice(None)
            z=x[j];s1,s2,lo,hi=sensitivity(z,u[sel],v[sel],b[sel])
            means=float(z.mean()) if len(z) else None
            sd=boots[:,j].std(ddof=1) if len(z) and np.ptp(z)>0 else 0.
            pval=1.
            if sd>0:
                err=abs(boots[:,j]-means)
                pval=(1+int((err>=abs(means)).sum()))/(B+1)
                maxima[fam]=np.maximum(maxima[fam],err/sd)
            rows.append(dict(site=site,family=fam,left=a,right=c,metric=m,n=len(z),estimate=means,sd=sd,p=pval,
                             source_equal=s1,target_equal=s2,delete_min=lo,delete_max=hi))
        print('BOOT',site,now(),flush=True)
    summary={}
    for f,dist in maxima.items():
        crit=float(np.quantile(dist,.95,method='linear'))
        family=sorted([z for z in rows if z['family']==f],key=lambda r:r['p'])
        adj=0
        for i,z in enumerate(family):
            adj=min(1.,max(adj,z['p']*(len(family)-i)))
            lo=hi=None
            if z['estimate'] is not None:
                lo=z['estimate']-crit*z['sd'];hi=z['estimate']+crit*z['sd']
            z.update(critical=crit,p_holm=adj,lower=lo,upper=hi,passed=int(lo is not None and lo>0 and adj<.05 and z['sd']>0))
        summary[f]=dict(critical=crit,total=len(family),passed=sum(z['passed'] for z in family))
    result=grade(rows,summ)
    files={'metrics':perf,'balance':balance,'windows':windows,'contrasts':rows}
    for k,q in files.items():put(k,q)
    save(R/'stats.json',dict(start=start,end=now(),seconds=time.perf_counter()-tic,draws=B,gate=hashf(R/'gate.json'),
        files=hashes([k+'.csv' for k in files]),summary=summary,sites=summ,decision=result))
    print(summary,result,flush=True)
if __name__=='__main__':run()
