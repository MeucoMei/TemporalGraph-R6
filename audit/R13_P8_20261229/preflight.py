from history import *
from test8 import forecast
import math,platform
def verify_features():
    rng=np.random.default_rng(481)
    arr=np.c_[np.arange(48),np.roll(np.arange(48),1),np.arange(48)+10,np.zeros(48,int)]
    S=State(arr)
    past=[]
    def add(i,j,t):
        S.update(i,j,t,0);past.append((i,j,t))
    for row in arr.tolist():add(*row[:3])
    for t in range(70,350):
        i,j=rng.choice(48,2,replace=False);add(int(i),int(j),400*t)
    m=0;worst=0.
    for u in range(0,48,4):
        t=140000
        ids=S.universe(u,t);Y=S.features(ids,t,u)
        I=lambda x:{a for a,b,_ in past if b==x}
        O=lambda x:{b for a,b,_ in past if a==x}
        ratio=lambda x:len(I(x)&O(x))/len(I(x))
        for row,v in zip(Y,ids.tolist()):
            assert v!=u and v not in O(u)
            times=[h for a,b,h in past if b==v];out=[h for a,b,h in past if a==v]
            rev=[h for a,b,h in past if a==v and b==u]
            T=lambda i,j:max(h for a,b,h in past if (a,b)==(i,j))
            d=lambda w,s:sum(math.exp((h-t)/s) for h in w)
            z=[len(times),len(I(v)),len(out),t-max(times),t-min(times),d(times,86400),len(O(u)&O(v)),len(O(u)&I(v)),float(bool(rev)),len(rev),t-max(rev) if rev else 0,ratio(u),ratio(v),
                len(I(u)&I(v)),len(I(u)&O(v)),t-max(out) if out else 0,d(times,3600),d(out,86400),
                sum(math.exp((T(u,i)+T(i,v)-2*t)/86400) for i in O(u)&I(v))]
            target=np.array([x if k in (8,11,12) else math.log1p(x) for k,x in enumerate(z)])
            worst=max(worst,float(abs(row-target).max()));m+=1
    assert worst<1e-12
    return dict(candidates=m,max_error=worst)
class Mock:
    def __init__(self,k,z):self.k=k;self.z=z
    def num_feature(self):return self.k
    def predict(self,x,num_threads):return self.z
def synthetic():
    rng=np.random.default_rng(1808);n=128;counts=defaultdict(int)
    for j in range(30):
        X=rng.random((n,19));X[:,8]=np.arange(n)%4==0
        X[:,0]=np.arange(n)[::-1]
        if j%3==1:X[:10,8]=0
        if j%3==2:X[:,8]=0
        b=np.zeros(9);b[0]=1;b[8]=22
        r=rng.random(n);s=rng.random(n)
        r[[20,24]]=3;s[[20,24]]=4
        if j>=24:r[:]=0.;s[:]=0.
        a,extra,d=forecast(X,b,dict(plain=Mock(8,rng.random(n)),tree=Mock(13,r),rich=Mock(19,s)))
        for k in ('adapt_trigger','adapt_multi','adapt_blocked','adapt_allU'):counts[k]+=int(d[k])
        assert len(a)==20 and 0<=extra['tau']<=.1 and np.all(extra['cover8']>=extra['cover7'])
    assert counts['adapt_multi']>0
    return counts
if __name__=='__main__':
    assert not __import__('sys').flags.optimize
    R=dict(start=stamp(),python=platform.python_version(),code='No outcome scores. Synthetic models and existing source checks.')
    R.update(features=verify_features(),forecasts=synthetic())
    for site in sites:
        a,m=ingest(site)
        assert a.shape==(100000,4) and m['candidate_min'][1]>=101 and min(m['reverse_queries'][1:])>=300
        R[site]=dict(events=len(a),sha=m['sha'],member=m['member_sha'])
    assert read(root/'math/quota_check.json')['script_sha256']==filehash(root/'math/quota_check.py')
    R.update(end=stamp(),status='PASS',sha256={k:filehash(root/k) for k in 'protocol.md history.py allocate.py test8.py bidir.py merge.py fit.py gate8.py stat8.py recheck8.py sources/structure8.json preflight.py'.split()})
    write(root/'preflight.json',R)
    print(R)
