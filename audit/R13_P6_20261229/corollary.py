"""Post-registration deterministic audit of a necessary sign condition.
Only the past directed edge set and sealed metrics are used. No scoring or fitting.
"""
from history import *
from itertools import groupby
import csv,lock
def run():
    assert not __import__('sys').flags.optimize
    pin=lock.check()
    result=dict(scope='post hoc identity and sign verification only',start=stamp(),script=filehash(Path(__file__)),lock=pin,sites={})
    rows=list(csv.DictReader((root/'account.csv').open(encoding='utf8')))
    for site in keys:
        r=read(root/(site+'_test.json'));f=priv/(site+'.npz')
        assert r['rows_sha256']==filehash(f) and r['lock']==pin
        a,meta,c=ingest(site);seen=set();ix=0
        with np.load(f,allow_pickle=False) as z:
            t,u,v=[z[k] for k in ('t','u','v')]
            mark=np.zeros(len(t),bool)
            for ti,grp in groupby(a.tolist(),key=lambda e:e[2]):
                pairs={(s,d) for s,d,_ in grp}
                while ix<len(t) and t[ix]==ti:
                    assert (u[ix],v[ix]) in pairs and (u[ix],v[ix]) not in seen
                    mark[ix]=(v[ix],u[ix]) in seen
                    ix+=1
                seen.update(pairs)
            assert ix==r['queries']
            data=dict(query_metrics_sha256=filehash(f),marked=int(mark.sum()),unmarked=int((~mark).sum()))
            base,brm,mix,full=[z[k][:,0] for k in ('base','brm','globalmix','full')]
            q=brm-mix;tol=1.e-12
            data.update(unmarked_max_abs_identity_error=float(np.max(abs(brm[~mark]-np.maximum(base[~mark]-.1,full[~mark])))),
                 unmarked_violations=int(np.sum(q[~mark]>tol)),strict_gains=int(np.sum(q>tol)),marked_gains=int(np.sum(q[mark]>tol)),
                 marked_RR_contribution=float(q[mark].sum()/ix),unmarked_RR_contribution=float(q[~mark].sum()/ix),net=float(q.mean()))
            assert data['unmarked_max_abs_identity_error']<tol and data['unmarked_violations']==0
            x,=[x for x in rows if x['site']==site and x['method']=='brm' and x['ref']=='globalmix']
            assert int(x['wins'])==data['strict_gains']==data['marked_gains']
            assert abs(float(x['delta'])-data['net'])<tol
            assert abs(data['net']-data['unmarked_RR_contribution']-data['marked_RR_contribution'])<tol
            result['sites'][site]=data
    result.update(end=stamp(),status='PASS',tolerance=tol)
    write(root/'corollary.json',result)
if __name__=='__main__':run()
