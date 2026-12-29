"""Supplementary arithmetic after registration. No new hypothesis tests or selection."""
from history import *
import csv
out=[]
for site in keys:
    r=read(root/(site+'_test.json'))
    f=priv/(site+'.npz')
    assert r['rows_sha256']==filehash(f)
    with np.load(f,allow_pickle=False) as z:
        for a,b in [('full','base'),('brm','base'),('brm','globalmix'),('brm','det'),('brm','full'),
                     ('brm','lgbm'),('xbrm','xbase'),('xbrm','xfull')]:
            x=z[a][:,0]-z[b][:,0]
            # Ignore machine-noise changes only in sign counts.
            out.append(dict(site=site,method=a,ref=b,n=len(x),wins=int((x>1e-12).sum()),
                unchanged=int((abs(x)<=1e-12).sum()),losses=int((x<-1e-12).sum()),
                positive_part=float(np.maximum(x,0).mean()),negative_part=float(np.minimum(x,0).mean()),
                delta=float(np.mean(x)),largest_drop=float(min(x)),largest_gain=float(max(x))))
with (root/'account.csv').open('x',encoding='utf8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
