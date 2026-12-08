import numpy as np
from diagnose import History,feat,fit,evaluate
# same timestamp events must not count as prior; duplicate first pair represented once.
s=np.array([0,1,0,0,1,0,0,1]);d=np.array([0,1,1,1,2,2,1,0]);t=np.array([0.,0.,1.,1.,1.,2.,86401.,86401.]);h=History(s,d,t);assert h.q.tolist()==[2,5,7];checked=0
for k,u,w,now,allowed,dc,dd,dm,sd,sm,first in h.replay(h.q):
 old=t<now;recent=old&(t>=now-86400);month=old&(t>=now-2592000);np.testing.assert_array_equal(dc,np.bincount(d[old],minlength=3));np.testing.assert_array_equal(dd,np.bincount(d[recent],minlength=3));np.testing.assert_array_equal(dm,np.bincount(d[month],minlength=3));assert sd==sum(recent&(s==u)) and sm==sum(month&(s==u));expected=set(d[old])-set(d[(s==u)&(t<=now)]);assert set(allowed)==expected;checked+=1
assert checked==3
# all-score ties are midranks, not ordinal or positive-first ranking.
x=np.zeros((2,5,12),np.float32);v,e=evaluate(x,[0],np.array([0.]));np.testing.assert_allclose(v[:,0],1/3);np.testing.assert_allclose(v[:,1],.5)
# deterministic fit and positive direction in controlled toy case.
rng=np.random.default_rng(0);x=rng.normal(size=(200,5,12)).astype(np.float32);x[:,0,4]+=2;b,f=fit(x,[4]);assert f['success'] and b[0]>0
print('PASS: strict timestamp, duplicate first edge, candidate exclusions, window counts, ties, direction of conditional fit')
