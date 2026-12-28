"""Independent finite enumeration of half-rank bounds including arbitrary swap budgets."""
from pathlib import Path
import ast,itertools as it,json,hashlib
import numpy as np
d=Path(__file__).resolve().parent
source=(d/'scores.py').read_bytes()
def req(ok,msg):assert ok,msg
def brute(n):
    global checks,worlds
    module=ast.parse(source)
    fn=next(x for x in module.body if isinstance(x,ast.FunctionDef) and x.name=='bounds')
    for c in ast.walk(fn):
        if isinstance(c,ast.Constant) and c.value in (100,202):c.value=n if c.value==100 else 2*(n+1)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'bounds','exec'),globals())
    masks=np.array(list(it.product([0,1],repeat=n)),dtype='i1')
    for w,b in it.product([-2,-1,0,1,2],[0,1]):
        for count in range(n+1):
            m=masks[masks.sum(1)==count]
            # Every score tuple up to permutation. The target is zero by translation.
            z=np.array(list(it.combinations_with_replacement(range(-2,3),n)),dtype=float)
            Z=z[:,None,:]+m[None,:,:]*w
            ranks=1+(Z>b*w).sum(-1)+.5*(Z==b*w).sum(-1)
            p=np.c_[np.zeros(len(z)),z][:,None,:]
            v=np.c_[np.full(len(m),b),m][None,:,:]
            target,lo,hi,slo,shi=bounds(np.broadcast_to(p,(len(z),len(m),n+1)),w,np.broadcast_to(v,(len(z),len(m),n+1)))
            assert np.array_equal(1/ranks,target)
            assert (lo==1/ranks.max(1)[:,None]).all() and (hi==1/ranks.min(1)[:,None]).all()
            t=lambda x:(x>b*w)*1.+.5*(x==b*w)
            delta=t(z+w)-t(z)
            for i,mask in enumerate(m):
                dist=(m!=mask).sum(-1)//2
                mat=delta[:,mask==1];rest=delta[:,mask==0]
                for h in range(min(count,n-count)+1):
                    tr=ranks[:,dist<=h]
                    if h==1 or (h==0 and count in [0,n]):
                        assert np.array_equal(slo[:,i],1/tr.max(1)) and np.array_equal(shi[:,i],1/tr.min(1))
                    for sign in [1,-1]:
                        add=-np.sort(-sign*rest,axis=1)[:,:h]
                        rem=np.sort(sign*mat,axis=1)[:,:h]
                        pred=sign*ranks[:,i]+np.maximum(add-rem,0).sum(1)
                        assert np.array_equal(pred,(sign*tr).max(1))
                        checks+=len(z)
                worlds+=len(z)
checks=worlds=0
for n in range(1,8):brute(n)
print(json.dumps(dict(status='PASS',cases=worlds,budget_extrema=checks,source=hashlib.sha256(source).hexdigest(),target=0,n='1..7',scores_and_weight='-2..2 integer including ties',marks='every binary vector'),indent=2))
