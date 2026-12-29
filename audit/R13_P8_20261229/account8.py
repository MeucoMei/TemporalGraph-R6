"""Secondary descriptive accounting on sealed records. No significance tests, no scoring or fitting."""
from history import *
import csv
def save8(f,rows):
    with (root/f).open("x",encoding="utf-8",newline="") as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def run():
    audit=read(root/'gate8.json')
    assert audit['status']=='PASS' and read(root/'recheck8.json')['status']=='PASS'
    tables=[];flows=[];record=dict(start=stamp(),scope="descriptive post-test accounting only",
        sha256=filehash(Path(__file__)),inputs=audit['results'],sites={})
    for s in sites:
        f=priv/(s+'.npz')
        assert filehash(f)==audit['results'][s]
        with np.load(f,allow_pickle=False) as a:z=dict(a)
        U=z['U'];n=len(U);tau=z['tau'];Z=z['blocked'];p=tau>1e-7
        assert (z['cover7']<=z['cover8']).all() and (z['cover7']<=z['coverMatch']).all()
        new=z['cover8']&~z['cover7'];unchanged=~z['cover8']
        assert np.all(U[new]) and np.max(abs(z['base'][unchanged]-z['adapt'][unchanged]),initial=0.)<1e-7
        rates=read(root/(s+'_test.json'))['audit']
        assert int(Z.sum())==rates['adapt_blocked']['positive']
        record['sites'][s]=dict(n=n,positive=int(p.sum()),zero_cap=int(Z.sum()),mean=float(tau.mean()),
            mean_if_positive=float(tau[p].mean()) if p.any() else None,
            percentiles_0_25_50_75_95_100=np.percentile(tau,[0,25,50,75,95,100]).tolist(),
            max_positive_tau=float(tau.max()),inactive=int(unchanged.sum()))
        for g,m in [('U',U),('V',~U)]:
            for L,R in [('adapt','bprr'),('adapt','strict'),('adapt','fixed'),('adapt','individual'),('adapt','base')]:
                v=z[L][m,0]-z[R][m,0]
                flows.append(dict(site=s,group=g,left=L,right=R,n=len(v),delta=float(v.mean()),share=len(v)/n,
                    total_contribution=float(v.sum()/n),positive=float(np.maximum(v,0).sum()/n),
                    negative=float(np.minimum(v,0).sum()/n)))
            for cell,sel in [('all',m),('active_core',m&z['cover7']),('extra',m&new),
                             ('outside',m&unchanged),('zero_ceiling',m&Z),('positive_budget',m&p),
                             ('zero_budget',m&~p),('other',m&~Z)]:
                r=dict(site=s,group=g,subset=cell,n=int(sel.sum()))
                for k in ('base','bprr','adapt','strict','fixed','individual','rich'):
                    r[k+'_expected_hits10']=z[k][sel,3].sum()
                    r[k+'_sum_rr']=z[k][sel,0].sum()
                tables.append(r)
        for L,R in set((e['left'],e['right']) for e in flows):
            assert abs(sum(x['total_contribution'] for x in flows if (x['site'],x['left'],x['right'])==(s,L,R))-(z[L][:,0]-z[R][:,0]).mean())<1e-12
    save8('strata.csv',tables);save8('contributions.csv',flows)
    record.update(status='PASS',end=stamp(),files={k:filehash(root/k) for k in ['strata.csv','contributions.csv']})
    write(root/'account8.json',record)
    print('PASS',record['end'])
if __name__=='__main__':run()
