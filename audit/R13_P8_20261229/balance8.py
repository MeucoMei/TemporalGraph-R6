"""Retrospective per-site accounting, no fitted scores recalculated and no new trials."""
from history import *
import csv
def effective(z):
    f=np.unique(z,return_counts=True)[1]/len(z)
    return dict(distinct=len(f),max_share=float(max(f)),inverse_concentration=float(1./(f@f)))
if __name__=='__main__':
    assert not __import__('sys').flags.optimize and read(root/'recheck8.json')['status']=='PASS'
    R=dict(start=stamp(),script=filehash(Path(__file__)),scope='post-test descriptive accounting, no tests',sites={})
    for site in sites:
        path=priv/(site+'.npz')
        assert filehash(path)==read(root/'gate8.json')['results'][site]
        with np.load(path,allow_pickle=False) as f:z=dict(f)
        T=R['sites'][site]=dict(input=filehash(path),groups={},balance={},target_seat={})
        U=z['U'];V=~U
        for g,sel in [('U',U),('V',V),('all',np.ones(len(U),bool))]:
            T['groups'][g]={k:effective(z[k][sel]) for k in ('u','v')}
        for metric,j in [('hits10',3),('mrr',0)]:
            delta=z['adapt'][:,j]-z['bprr'][:,j]
            parts={k:float(delta[U&sel].sum()) for k,sel in [('core',z['cover7']),('extra',z['cover8']&~z['cover7']),('outside',~z['cover8'])]}
            assert abs(sum(parts.values())-delta[U].sum())<1e-9
            T['balance'][metric]=dict(parts=parts,total=float(delta[U].sum()),denominator=int(U.sum()))
        for g,sel in [('V_zero',V&z['blocked']),('U_zero',U&z['blocked'])]:
            T['target_seat'][g]=dict(n=int(sel.sum()),expected={k:float(z[k][sel,3].sum()) for k in ['adapt','strict','fixed','bprr','rich']})
        # Compare groups with a common head under a matched proxy and eligibility rule.
        assert np.all(z['strict'][V&z['blocked'],3]<1.e-7)
        assert np.array_equal(z['cover7'][V],z['cover8'][V])
    R.update(end=stamp(),status='PASS')
    write(root/'balance8.json',R)
    print(R['status'])
