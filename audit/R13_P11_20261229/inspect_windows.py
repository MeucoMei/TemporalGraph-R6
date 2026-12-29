"""Verify independently rounded float32 means exactly against sealed data."""
from events import *
import csv
rows=list(csv.DictReader((R/'windows.csv').open(encoding='utf8')))
out={}
for s in sites:
    p=P/(s+'.npz')
    assert hashf(p)==read(R/(s+'_score.json'))['sha']
    with np.load(p,allow_pickle=False) as data:a=data['signal'][1].reshape(-1,20)
    assert a.dtype==np.float32
    row,=[q for q in rows if q['site']==s and q['term']=='placebo']
    y=a[:,0];m=a[:,1:].mean(1);v=y-m
    x=dict(positive=str(y.mean()),other=str(a[:,1:].mean()),difference=str(v.mean()),above=str((v>0).sum()),below=str((v<0).sum()))
    assert all(row[k]==t for k,t in x.items())
    out[s]=x
save(R/'window_check.json',dict(time=now(),script=hashf(R/'inspect_windows.py'),table=hashf(R/'windows.csv'),status='PASS',exact=out))
