"""Check declared labels, synthetic arithmetic and independent paired reassembly."""
from inference import *
def check_pairs():
    expected=['T C logp','T S logp','T C mrr','matched control signal','C E logp','C E mrr','T S mrr','T C hit1','T C hit3','T C hit10']
    assert [*map(' '.join,pairs)]==expected
    assert methods==['E','C','T','S'] and metrics==['logp','mrr','hit1','hit3','hit10']
def selfcheck():
    check_pairs()
    rng=np.random.default_rng(912)
    a=rng.integers(-2,3,(300,20)).astype(float)
    y=metric(a);err=0.
    for z,p in zip(a,y):
        ranks=np.nonzero(np.sort(z)[::-1]==z[0])[0]+1
        expected=[math.log(np.exp(z[0])/np.exp(z).sum()),np.mean(1/ranks),*[np.mean(ranks<=j) for j in (1,3,10)]]
        err=max(err,max(abs(expected-p)))
    assert err<1e-12
    X=np.zeros((2000,52),np.float32);X[:,30]=4;X[:,41:47]=[2,2,1,0,1,0];X[:,50]=2
    z=signals(X,1,1)
    assert np.all(z[0]==1.) and set(np.unique(z[1]))=={-1.,0.,1.}
    for k in methods:
        t=design(X,z,k);assert t.shape[1]==dict(E=30,C=50,T=51,S=51)[k]
        if k in 'TS':assert np.all(t[:,50]==z[int(k=='S')])
    r=dict(status='PASS',time=now(),ties=len(y),max_error=err,signal_cases=len(X),
           source=hashes(['evaluate.py','events.py','probe.py','inference.py','check.py']))
    save(R/'tests.json',r);print(r)
def verify():
    check_pairs()
    S=read(R/'stats.json')
    assert S['gate']==hashf(R/'gate.json') and S['files']==hashes(S['files'])
    met=list(csv.DictReader((R/'metrics.csv').open(encoding='utf8')))
    con=list(csv.DictReader((R/'contrasts.csv').open(encoding='utf8')))
    bal=list(csv.DictReader((R/'balance.csv').open(encoding='utf8')))
    checks=[];peaks=np.zeros((2,5000));todo=[]
    def compare(x,y):
        if y is None:assert x=='' or x is None
        else:checks.append(abs(float(x)-y))
    assert (len(met),len(con),len(bal))==(24,60,78)
    for si,s in enumerate(sites):
        d,st=audit(s);u,v,t=d['meta'].T;w=d['matched'];ix=w[:,0].astype(int);y=d['metrics']
        for k,z in zip(methods,y):
            a,=[r for r in met if r['model']==k and r['site']==s]
            for j,l in enumerate(metrics):compare(a[l],np.average(z[:,j]))
        for j,l in enumerate(matched):
            a,=[r for r in bal if r['feature']==l and r['site']==s]
            if not len(w):continue
            x1,x2=w[:,2+j],w[:,15+j];sd=math.sqrt((np.var(x1)+np.var(x2))*.5)
            compare(a['smd'],(np.mean(x1)-np.mean(x2))/sd if sd else 0.)
        E,C,T,Y=y
        data=[T[:,0]-C[:,0],T[:,0]-Y[:,0],T[:,1]-C[:,1],w[:,-1],C[:,0]-E[:,0],C[:,1]-E[:,1],T[:,1]-Y[:,1],
              T[:,2]-C[:,2],T[:,3]-C[:,3],T[:,4]-C[:,4]]
        rng=np.random.Generator(np.random.PCG64(11301+si));res=[[] for z in data]
        block=np.floor(20.*(t-t.min())/(t.max()+1-t.min())).astype(int)
        for l in range(0,5000,32):
            k=min(32,5000-l)
            def weights(ids):
                lev=np.unique(ids);return rng.standard_exponential((k,len(lev)))[:,np.searchsorted(lev,ids)]
            q=weights(u)*weights(v)*rng.standard_exponential((k,20))[:,block]
            m=q[:,ix]*weights(w[:,1])
            for j,x in enumerate(data):
                if not len(x):continue
                wt=m if j==3 else q
                res[j].extend(((wt@x)/np.sum(wt,axis=1)).tolist())
        for j,(x,z) in enumerate(zip(data,res)):
            f=int(j>=4);a,b,c=pairs[j];row,=[r for r in con if r['site']==s and (r['left'],r['right'],r['metric'])==(a,b,c)]
            assert row['family']==['primary','secondary'][f] and len(x)==int(row['n'])
            est=np.mean(x) if len(x) else None
            sd=np.std(z,ddof=1) if len(x) and np.ptp(x)>0 else 0.
            compare(row['estimate'],est);compare(row['sd'],sd)
            if sd:
                err=np.abs(np.asarray(z)-est);peaks[f]=np.maximum(peaks[f],err/sd)
                p=(1+sum(err>=abs(est)))/5001
            else:p=1.
            compare(row['p'],p);todo.append((f,p,row,est,sd))
        print('CHECKED',s,flush=True)
    for f,n in enumerate([24,60-24]):
        z=sorted(peaks[f]);crit=z[4749]*.95+z[4750]*.05
        rows=sorted([q for q in todo if q[0]==f],key=lambda r:r[1]);assert len(rows)==n
        for i,(_,p,row,est,sd) in enumerate(rows):
            adj=min(1.,max(rows[h][1]*(n-h) for h in range(i+1)))
            compare(row['critical'],crit);compare(row['p_holm'],adj)
            compare(row['lower'],None if est is None else est-crit*sd)
            compare(row['upper'],None if est is None else est+crit*sd)
            assert int(row['passed'])==int(bool(sd and est>crit*sd and adj<.05))
    print(len(checks),max(checks))
    assert max(checks)<=1e-11
    save(R/'recheck.json',dict(time=now(),status='PASS',stats=hashf(R/'stats.json'),program=hashf(R/'check.py'),metrics=len(met),contrasts=len(con),balance=len(bal),comparisons=len(checks),max_abs_error=max(checks),tolerance=1.e-11))
if __name__=='__main__':
    if sys.argv[1]=='self':selfcheck()
    else:verify()
