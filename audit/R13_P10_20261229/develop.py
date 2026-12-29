from decision import *
import sys
def make(site,phase,scorers):
    t0=time.perf_counter()
    rec=dict(start=stamp(),code={k:filehash(root/k) for k in ['history.py','decision.py','develop.py','protocol.md',site+'_fit.json']})
    N=read(root/'sources/structure10.json')[site]['warm_first_role_unique'][2 if phase=='learn' else 3]
    arr=dict(x=np.empty((N,8,275)),y=np.empty((N,8,3)),proxy=np.empty((N,4,3)),changed=np.empty((N,8),bool),mrr=np.empty((N,5)))
    j=0
    for i,(S,t,u,ids,labels) in enumerate(stream(site,phase,rec),1):
        P=propose(S.features(ids,t,u),scorers)
        loc=np.array([np.flatnonzero(ids==v).item() for v in labels])
        y,Q,B=targets(P,loc);k=j+len(labels)
        for m,f in [('x','F'),('proxy','proxy'),('changed','changed')]:arr[m][j:k]=P[f]
        arr['y'][j:k]=y;arr['mrr'][j:k]=np.column_stack([B[:,0],Q[:,:4,0]])
        j=k
        if i%300==0:print('PROGRESS',phase,i,j,round(time.perf_counter()-t0,2),flush=True)
    assert j==N and all(np.isfinite(x).all() for x in arr.values())
    path=priv/(site+'_'+phase+'.npz')
    with path.open('xb') as f:np.savez(f,**arr)
    rec.update(seconds=time.perf_counter()-t0,end=stamp(),out=path.name,sha256=filehash(path))
    write(root/(site+'_'+phase+'.json'),rec)
    print('STAGE',site,phase,rec['seconds'],flush=True)
    return arr
def run(site):
    assert __debug__ and site in sites and not (root/'lock.json').exists()
    tic=time.perf_counter();r=dict(start=stamp());M=models(site)
    x=make(site,'learn',M)
    start=time.perf_counter();model=fit_ridge(x['x'],x['y']);del x
    f=priv/(site+'_ridge.npz')
    with f.open('xb') as h:np.savez(h,**model)
    print('RIDGE',site,stamp(),flush=True)
    r.update(ridge_seconds=time.perf_counter()-start,model=filehash(f),site=site,counts={},bias={})
    x=make(site,'cal',M)
    raw=raw_prediction(x['x'],x['changed'],model)
    for k,j in [('direct',0),('narrow',4),('proxy',0)]:
        pred=x['proxy'] if k=='proxy' else raw[:,j:j+4]
        d,c=calibrate(pred,x['changed'][:,j:j+4],x['y'][:,j:j+4])
        r['counts'][k]=c;r['bias'][k]=d.tolist()
    means=x['mrr'].mean(0)
    r.update(calibration_means=means.tolist(),best=int(means.argmax()),bindings={k:filehash(root/k) for k in [site+'_learn.json',site+'_cal.json','develop.py','decision.py']},end=stamp(),seconds=time.perf_counter()-tic)
    write(root/(site+'_develop.json'),r)
    print('DONE',site,r['end'],r['seconds'])
if __name__=='__main__':run(sys.argv[1])
