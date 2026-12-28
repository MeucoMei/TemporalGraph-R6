"""Independent post-run arithmetic audit. No predictors or model weights used."""
from read_ext import *
import json
root=P('/pub/confirmation')
ds='email-dnc'
m,data,q,c=data_ext(True)
t,s,d=data.ts,data.src,data.dst
rec=read('/pub/test-email-dnc.json')
with np.load(pin('/saved/paired_PRIVATE.npz',rec['paired']),allow_pickle=False) as ar:
    D={k:ar[k] for k in ar.files}
assert np.array_equal(q,D['q'])
# Independently enumerate previous senders via plain sets, no key compression.
seen=set();start=0;bits=[]
for i,qq in enumerate(q):
    while t[start]<t[qq]:
        seen.add((s[start],d[start]));start+=1
    assert (s[qq],d[qq]) not in seen
    bits.append([[int((y,s[qq]) in seen) for y in [d[qq],*c[i,p]]] for p in (0,1)])
bits=np.asarray(bits)
assert np.array_equal(bits[:,0,0],D['reverse'])
gen=np.random.Generator(np.random.PCG64(13003))
fac=[np.unique(D[k],return_inverse=True) for k in ('src','dst','block')]
B=[];Z=[]
for _ in range(125):
    f1,f2,f3=[gen.exponential(size=(16,len(vals)))[:,idx.ravel()] for vals,idx in fac]
    B.append(f1*f2*f3);Z.append(gen.exponential(size=(16,3)))
B=np.vstack(B);Z=np.vstack(Z)
err=[];nd=0
def compare(x,y):
    err.append(abs(float(x)-float(y)))
    assert err[-1]<1e-10
for st in ('early','late'):
    for p,po in enumerate(['ordinary','difficult']):
        def get(n):return D[st+'_'+n][:,:,p]
        def select(fn):return [r for r in rows(root/(fn+'.csv')) if r['stage']==st and r['pool']==po]
        x=np.array([get('DRV')-get('DR'),get('H_DRV')-get('H_DR')])
        b=bits[:,p,0];a=bits[:,p,1:].max(1)
        def eight(w,z):
            arr=[]
            for diff in x:
                def avg(mask):
                    uu=w[:,mask]
                    return ((uu@diff[:,mask].T)*z).sum(1)/(uu.sum(1)*z.sum(1))
                arr.extend([avg(b>=0),-avg(b==0),avg(b==1),avg((a==0)&(b==0))-avg((a==1)&(b==0))])
            return np.stack(arr,1)
        obs=eight(np.ones((1,len(q))),np.ones((1,3)))[0]
        mat=eight(B,Z);sd=mat.std(0,ddof=1)
        assert np.all(sd>1e-15)
        critical=np.percentile((abs(mat-obs)/sd).max(1),95)
        for j,r in enumerate(select('directions')):
            for name,value in zip(['estimate','lo','hi','sd','critical','lower','upper'],[obs[j],*np.percentile(mat[:,j],[2.5,97.5]),sd[j],critical,obs[j]-sd[j]*critical,obs[j]+sd[j]*critical]):compare(value,r[name])
        for r in select('omissions'):
            i=int(r['index'])
            w=(D['block']!=i)[None] if r['omit']=='block' else np.ones((1,len(q)))
            z=(np.arange(3)!=i)[None] if r['omit']=='seed' else np.ones((1,3))
            for item,key in zip(eight(w,z)[0],[v['target'] for v in select('directions')]):compare(item,r[key]);nd+=1
recheck()
print(json.dumps(dict(status='PASS',comparisons=len(err),omission_values=nd,maximum_error=max(err),tested_queries=len(q),inputs=rec['paired'],program=sha('/verify.py'),runtime=runtime())))
