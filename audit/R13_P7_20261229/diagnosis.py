"""Post hoc accounting only. Uses existing query metric files, no event or scoring call."""
from history import *
from stat7 import save
ans=[];hit=[];t0=stamp()
for site in sites:
    p=priv/(site+'.npz');assert filehash(p)==read(root/'gate7.json')['results'][site]
    with np.load(p,allow_pickle=False) as z:
        U=z['U'];n=len(U)
        for a,b in [('bprr','base'),('bprr','brm'),('bprr','tree'),('bprr','noRec')]:
            d=z[a][:,0]-z[b][:,0]
            for g,flag in [('U',U),('V',~U)]:
                ans.append(dict(site=site,comparison=b,group=g,n=int(flag.sum()),contribution=d[flag].sum()/n,
                            positive=np.maximum(d[flag],0).sum()/n,negative=np.minimum(d[flag],0).sum()/n,overall=d.mean()))
            assert abs(ans[-1]['contribution']+ans[-2]['contribution']-d.mean())<1e-12
        for g,flag in [('U',U),('V',~U)]:
            for j,K in enumerate([1,3,10],1):
                b=z['base'][:,j];t=z['tree'][:,j]
                for k,c in [('neither',(b==0)&(t==0)),('tree_only',(b==0)&(t==1)),('base_only',(b==1)&(t==0)),('both',(b==1)&(t==1))]:
                    h=flag&c
                    hit.append(dict(site=site,group=g,K=K,source=k,n=int(h.sum()),
                        **{m:float(z[m][h,j].sum()) for m in ('bprr','brm','individual','total','noRec','hybrid')}))
save('components.csv',ans);save('hit_account.csv',hit)
write(root/'diagnosis.json',dict(scope='Post hoc decomposition. No new endpoints tested or policies run.',start=t0,end=stamp(),
    source=filehash(Path(__file__)),results=read(root/'gate7.json')['results'],
    outputs={f:filehash(root/f) for f in ['components.csv','hit_account.csv']}))
