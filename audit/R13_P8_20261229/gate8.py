from history import *
from itertools import groupby
import sys,lock8,stat8
def audit(site,r):
    path=priv/(site+'.npz')
    assert r['site']==site and r['phase']=='test' and filehash(path)==r['rows_sha256']
    assert r['start']>read(root/'lock.json')['time']>read(root/(site+'_fit.json'))['end']
    a,meta=ingest(site)
    active=set();seen=set();send=set();out=defaultdict(set)
    rows=[];slots=0;h=hashlib.sha256();order=sorted(map(int,np.unique(a[a[:,3]==0,1])),key=lambda v:sha(('P8|'+str(v)).encode()))
    for t,grp in groupby(a,key=lambda z:z[2]):
        batch=[tuple(map(int,z)) for z in grp]
        if t>meta['cut_seconds'][1]:
            by=defaultdict(set)
            for i,j,_,k in batch:
                if k==0 and i in send and j in active and (i,j) not in seen:by[i].add(j)
            for i in sorted(by):
                candidates=active.difference(out[i]);candidates.discard(i)
                ids=[k for k in order if k in candidates]
                digest(h,[t,i]);digest(h,ids)
                for j in sorted(by[i]):
                    assert j in candidates
                    rows.append((t,i,j,int((j,i) not in seen)));slots+=len(candidates)
        for i,j,_,k in batch:
            if not k:active.add(j);send.add(i)
            seen.add((i,j));out[i].add(j)
    assert h.hexdigest()==r['list_sha256'] and len(rows)==r['queries'] and slots==r['slots']
    q=hashlib.sha256()
    with np.load(path,allow_pickle=False) as z:
        for x in rows:digest(q,x)
        assert q.hexdigest()==r['query_sha256'] and rows==list(zip(z['t'],z['u'],z['v'],z['U']))
        assert z['U'].dtype==bool
    for k in ('bprr','adapt','narrow','sameSize','strict','fixed','one','noRec','individual'):
        for m in ('abs_gap','residual','max_loss'):
            assert r['audit'][k+'_'+m]['max']<=1e-7+(0.1 if m=='max_loss' else 0.)
    assert r['queries']==r['lists']
    return r['rows_sha256']
if __name__=='__main__':
    assert not sys.flags.optimize
    rec=dict(start=stamp(),lock_sha256=lock8.check(),results={})
    for site in sites:
        r=read(root/(site+'_test.json'));assert r['lock']==rec['lock_sha256']
        rec['results'][site]=audit(site,r)
        print('REPLAY PASS',site,stamp(),flush=True)
    rec.update(end=stamp(),status='PASS')
    write(root/'gate8.json',rec);stat8.run()
