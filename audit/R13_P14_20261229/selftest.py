from risk import *
def check():
 z=np.array([[1,0,-1,-1,0,0,1,0,0],[2,1,-1,-1,1,0,8,1,0],[3,2,1,1,1,0,1,0,1],[3,3,1,1,1,0,4,0,1],[4,4,-1,-1,4,0,2,1,1],[5,1,2,2,1,0,1,1,1]])
 v=np.eye(len(z))
 c=Clock(z,v);c.advance(3);assert c.i==2
 p=c.pair(0,1)
 assert p[-10:]==[1,0,0,0,1,0,0,31*day,31*day,1]
 c.advance(4)
 assert c.pair(0,1)[-6:]==[0,2,2,1,1,0]
 c.advance(5)
 assert c.pair(0,4)[-10:]==[0,1,0,0,1,0,0,31*day,31*day,0]
 c.advance(6);assert c.pair(0,1)[-10:]==[0,0,2,3,1,0,0,31*day,31*day,0]
 for t in range(3,7):
  a=Clock(z,v);a.advance(t)
  b=Clock(z[z[:,0]<t],v[z[:,0]<t]);b.advance(t)
  zz=z.copy();zz[z[:,0]>=t,1:]=888
  w=Clock(zz,np.where((z[:,0]>=t)[:,None],-1,v));w.advance(t)
  assert a.pair(0,1)==b.pair(0,1)==w.pair(0,1)
 # All features at fixed u, t and fixed eligible shortlist are unchanged if the current recipient changes.
 t=dt(4);z=np.array([[t-25+i,i,-1,-1,i,0,1,0,0] for i in range(23)]+[[t,0,1,1,1,0,1,0,1],[t,0,2,2,2,0,1,0,1]])
 def simulate(z):
  v=np.eye(len(z));c=Clock(z,v);c.advance(t)
  key,choices,fn,active,nei,hits=next(history(z,v,[],t+1))
  assert 1 not in choices and z[-1,2] not in choices and 0 not in choices
  return np.array([a+c.pair(0,w) for a,w in zip(fn([1]+list(range(3,22))),[1]+list(range(3,22)))])
 a=simulate(z);z[-1,2:5]=22;z[-2,6:]=[100,1,0];b=simulate(z)
 assert np.array_equal(a,b) and a.shape==(20,137)
 ar=np.arange(40*137).reshape(2,20,137)
 order=np.array([list(range(20))[::-1]]*2)
 assert [design(ar,order,k).shape[1] for k in methods]==[83,127,131,137,137,128]
 assert np.array_equal(design(ar,order,'S')[:,131:],ar[:,::-1,131:].reshape(-1,6))
 assert np.array_equal(design(ar,order,'W')[:,-1],ar.reshape(-1,137)[:,132])
 return ['simultaneous','known_counts','unknown_reference','reset','strict_prefix','perturb_current_and_future','two_true_items','six_designs','joint_permutation','count_control']
if __name__=='__main__':
 print(check())
