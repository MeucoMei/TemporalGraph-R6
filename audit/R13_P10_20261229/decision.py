"""Frozen P10 scoring. No current outcomes in propose, choose, raw_prediction or apply."""
from history import *
import lightgbm as lgb,net
def models(site):
    f=read(root/(site+'_fit.json'))
    for k,h in f['code'].items():assert filehash(root/k)==h
    for k,h in f['models'].items():assert filehash(priv/k)==h
    b=np.load(priv/(site+'.npy'),allow_pickle=False)
    trees={k:lgb.Booster(model_file=str(priv/(site+'_'+k+'.txt'))) for k in ('tree','plain','rich','plus','specialist')}
    for k,m in trees.items():
        assert m.num_trees()==32 and m.feature_name()==names[:{'tree':13,'plain':8,'rich':19}.get(k,24)]
    return b,trees
def rank(order):
    r=np.empty(order.shape,np.int64)
    r[order]=np.arange(1,len(r)+1)
    return r
def rr(order):
    k=rank(order)
    return np.column_stack([1./k,k<=1,k<=3,k<=10])
def sort(s):return np.argsort(-s,kind='stable')
def promote(B,U):
    c=B.copy();ix=np.flatnonzero(U[B]);n=min(10,len(ix))
    ix[:n]=np.minimum(ix[:n],2*np.arange(n))
    mask=np.zeros(len(B),bool);mask[ix]=True
    c[mask]=B[U[B]];c[~mask]=B[~U[B]]
    return c
def propose(X,models):
    b,T=models
    U=X[:,8]==0
    scores={k:m.predict(X[:,:m.num_feature()],num_threads=1) for k,m in T.items()}
    base=X[:,:8]@b[:8];full=base+b[8]*~U
    P=net.opinions(scores['rich'],scores['tree'],full)
    old=sort(base);R=sort(scores['rich']);A=sort(scores['plus'])
    special=sort(scores['specialist']);special=special[U[special]]
    B=R.copy();B[U[B]]=special
    C=promote(B,U)
    D=A.copy();D[U[D]]=special
    wide=[A,B,C,D]
    prev=np.zeros(len(R),bool);prev[old[:10]]=True;prev[sort(scores['tree'])[:10]]=True
    prev[R[U[R]&~prev[R]][:6]]=True
    slot=prev[R];narrow=[]
    for order in wide:
        z=R.copy();z[slot]=order[prev[order]];narrow.append(z)
    feats=[];ischange=[];proxies=[];masks=[]
    fn=np.array([0,1,2,4,9])
    def points(o):
        i=o[fn]
        return np.r_[X[i].ravel(),*[scores[m][i] for m in ('rich','plus','specialist')],U[o[:10]].mean()]
    one=points(R)
    mR=rr(R)
    p=P.mean(axis=0)
    top=np.zeros(len(U),bool);top[R[:10]]=True
    for j,group in enumerate((wide,narrow)):
        mask=top.copy()
        for order in group:
            mask[order[:10]]=True
            feats.append(np.r_[one,points(order),top[order[:10]].mean(),(order[:10]==R[:10]).mean(),np.log(len(U))])
            ischange.append(bool(np.any(order!=R)))
            if j==0:
                diff=rr(order)-mR
                proxies.append([p@diff[:,0],(p*U)@diff[:,0],(p*U)@diff[:,3]])
        masks.append(mask)
    assert np.all(~masks[1]|masks[0]|prev) and np.all(masks[0][top]) and np.all(masks[1][top])
    assert np.isfinite(feats).all() and np.isfinite(proxies).all()
    return dict(U=U,R=R,orders=wide+narrow,F=np.stack(feats),changed=np.array(ischange),
        proxy=np.array(proxies),cov=[top,*masks,prev],s=scores,old=old,P=P,base=base,full=full)
def fit_ridge(x,y):
    assert x.ndim==3 and x.shape[1:]==(8,275) and y.shape==(*x.shape[:2],3)
    mu=x.mean(axis=0);sd=x.std(axis=0);sd[np.ptp(x,axis=0)==0]=1.
    m=y.mean(0)
    G=[]
    for j in range(8):
        z=(x[:,j]-mu[j])/sd[j]
        L=z.T@z+.05*len(z)*np.eye(z.shape[1]);rhs=z.T@(y[:,j]-m[j])
        coef=np.linalg.solve(L,rhs)
        assert np.max(np.abs(L@coef-rhs))<1e-6
        G.append(coef)
    return dict(mu=mu,sd=sd,inter=m,coef=np.stack(G))
def raw_prediction(f,changed,model):
    y=model['inter']+np.einsum('...ij,ijk->...ik',(f-model['mu'])/model['sd'],model['coef'])
    return np.where(changed[...,None],np.clip(y,-1.,1.),0.)
def utility(y):return y@np.array([1.,.5,.05])
def choose(pred,changed):
    return np.where(changed.any(-1),np.argmax(np.where(changed,utility(pred),-np.inf),axis=-1),-1)
def calibrate(pred,changed,y):
    win=choose(pred,changed);d=[];count=[]
    for j in range(4):
        i=win==j
        d.append((y[i,j]-pred[i,j]).sum(0)/(100+i.sum()))
        count.append(int(i.sum()))
    return np.stack(d),count
def apply(pred,changed,bias,guard=True):
    j=int(choose(pred,changed))
    if j<0:return -1,0,np.zeros(3),np.zeros(3)
    z=pred[j];a=z+bias[j]
    ok=bool(utility(a)>0 and (not guard or a[0]>0) and .5*a[1]+.05*a[2]>0)
    return j,(j+1 if ok else 0),z,a
def targets(P,loc):
    u=P['U'][loc];baseline=rr(P['R'])[loc]
    Q=np.stack([rr(o)[loc] for o in P['orders']],axis=1)
    D=Q-baseline[:,None,:]
    return np.stack((D[:,:,0],D[:,:,0]*u[:,None],D[:,:,3]*u[:,None]),axis=2),Q,baseline
