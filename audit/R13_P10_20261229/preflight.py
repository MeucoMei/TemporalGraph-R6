from test10 import *
def start():
    assert __debug__ and not (root/'lock.json').exists()
    r=dict(start=stamp());tic=time.perf_counter()
    rng=np.random.default_rng(29100)
    x=rng.normal(size=(131,8,275));x[:,:,18]=0.;y=rng.normal(size=(131,8,3))*.1
    m=fit_ridge(x,y)
    h=raw_prediction(x,np.ones(x.shape[:2],bool),m)
    err=[]
    for j in range(8):
        z=(x[:,j]-x[:,j].mean(0))/m['sd'][j];k=z@z.T
        ph=y[:,j].mean(0)+k@np.linalg.solve(k+np.eye(len(k))*.05*len(k),y[:,j]-y[:,j].mean(0))
        err.append(abs(h[:,j]-ph).max())
    assert max(err)<1e-10
    r['dual_ridge_max_abs']=float(max(err))
    def zero():return np.zeros((4,3))
    changes=np.ones(4,bool)
    p=zero();p[3]=[-.01,.1,.2];p[2]=[.01,.01,0]
    assert apply(p,changes,zero())[1]==0 and apply(p,changes,zero(),False)[1]==4
    assert apply(p,~changes,zero())[0]==-1
    q=np.arange(4)*.5
    assert int(choose(zero(),changes))==0
    for _ in range(80):
        pred=rng.random((50,4,3))-.5; ch=rng.random((50,4))>.3; answer=rng.random((50,4,3))
        bias,count=calibrate(pred,ch,answer)
        cnt=np.zeros(4);d=zero()
        for i in range(50):
            allowed=np.flatnonzero(ch[i])
            if not len(allowed):continue
            top=max(allowed,key=lambda j:pred[i,j,0]+.5*pred[i,j,1]+.05*pred[i,j,2])
            cnt[top]+=1;d[top]+=answer[i,top]-pred[i,top]
        assert np.array_equal(cnt,count) and np.allclose(d/(cnt[:,None]+100),bias,rtol=0,atol=1e-13)
    r['calibration_examples']=4000
    for n in range(10,77):
        for v in (0,1,.15,.67):
            B=rng.permutation(n);U=rng.random(n)<v;C=promote(B,U)
            assert np.array_equal(C[U[C]],B[U[B]]) and np.array_equal(C[~U[C]],B[~U[B]])
            ref=list(B)
            for j,item in enumerate(B[U[B]][:10]):
                k=ref.index(item);ref.insert(min(k,2*j),ref.pop(k))
            assert np.array_equal(ref,C)
    r['promotion_examples']=268
    S=State(np.array([[1,5,2,0],[3,4,3,0],[1,2,2,0],[1,3,2,0]]))
    S.batch_update([[1,2,2,0],[1,2,2,0],[1,3,2,0],[2,4,2,0]])
    ids=S.universe(2,3);X=S.features(ids,3,2)
    assert X[ids==3,19].item()==np.log(2) and X[ids==3,20].item()==np.log(2)
    try:S.universe(2,2)
    except AssertionError:pass
    else:raise ValueError('same second')
    r['synthetic']={}
    for site in sites:
        state=load(site);mx=0.
        for i in range(21):
            X=rng.random((42+i,24))*4
            X[:,8]=(rng.random(len(X))<.1)
            if i<2:X[:,8]=i
            p,out,info,uncal,corrected,d,win,_=score(X,state)
            assert all(np.array_equal(np.sort(o),np.arange(len(X))) for o in p['orders'])
            for name,arr in out.items():
                assert np.allclose(arr.sum(0),out['rich'].sum(0),rtol=0,atol=1e-7)
            y,_,_=targets(p,np.arange(len(X)))
            assert np.max(abs(np.tensordot(p['P'].mean(0),y[:,:4],axes=1)-p['proxy']))<1e-12
            mx=max(mx,max(d))
        with np.load(priv/(site+'_cal.npz')) as t:
            fitted=raw_prediction(t['x'],t['changed'],state[1])
            for k,j in [('direct',0),('narrow',4),('proxy',0)]:
                pred=fitted[:,j:j+4] if k!='proxy' else t['proxy']
                bias,c=calibrate(pred,t['changed'][:,j:j+4],t['y'][:,j:j+4])
                assert np.allclose(bias,state[2][k],rtol=0,atol=1e-12)
            assert state[3]==t['mrr'].mean(0).argmax()
        r['synthetic'][site]=dict(inputs=21,maximum_error=mx,dev_calculation='PASS')
    r.update(status='PASS',end=stamp(),seconds=time.perf_counter()-tic,code={k:filehash(root/k) for k in 'preflight.py history.py develop.py decision.py test10.py fit.py allocate.py net.py bidir.py merge.py'.split()})
    write(root/'preflight.json',r)
    print('PASS',r['seconds'],r['dual_ridge_max_abs'])
if __name__=='__main__':start()
