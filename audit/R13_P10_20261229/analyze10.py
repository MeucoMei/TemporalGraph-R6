"""Registered calibration and decision accounting. Aggregates only."""
from history import *
from stat10 import save
def summary():
    chk=read(root/'gate10.json')
    assert __debug__ and chk['status']=='PASS' and chk['lock_sha256']==filehash(root/'lock.json')
    errors=[];counts=[];miss=[]
    for site in sites:
        f=priv/(site+'.npz')
        assert filehash(f)==chk['results'][site]
        with np.load(f,allow_pickle=False) as w:r=dict(w)
        for method,ix,which in [('direct',0,0),('narrow',1,3),('proxy',2,4)]:
            choose=r['chosen'][:,ix];decision=r['info'][:,which]
            dev=read(root/(site+'_develop.json'))
            for action,label in enumerate(['identity','A','B','C','D','all']):
                match=choose==action if action<5 else np.ones(len(choose),bool)
                counts.append(dict(site=site,method=method,proposal=label,
                    calibration_count=dev['counts'][method][action-1] if 1<=action<=4 else '',
                    proposals=int(match.sum()),activated=int((match&(decision>0)).sum())))
                for scope,mask in [('winner',match),('implemented',match&(decision>0))]:
                    for l,key in enumerate(['rr','u_rr','u_hit10']):
                        rec=dict(site=site,method=method,proposal=label,scope=scope,n=int(mask.sum()),metric=key)
                        truth=r['observed'][mask,ix,l]
                        rec['realized']=truth.mean() if len(truth) else ''
                        for name in ['uncal','corrected']:
                            value=r[name][mask,which,l];err=value-truth
                            for kind,arr in [('mean',value),('bias',err),('mae',abs(err)),('rmse',err**2)]:
                                rec[name+'_'+kind]=(arr.mean()**(.5 if kind=='rmse' else 1)) if len(arr) else ''
                        errors.append(rec)
        for group,mask in [('all',r['t']>0),('U',r['U']),('V',~r['U'])]:
            for k in ['direct','raw','unguarded','narrow','proxy','best','plus','B','C','D']:
                delta=r[k]-r['rich']
                ref=r['reference'];hit=r[k][:,3]>0
                miss.append(dict(site=site,group=group,method=k,n=int(mask.sum()),
                    gain=delta[mask,0].clip(min=0).sum(),loss=(-delta[mask,0]).clip(min=0).sum(),
                    changed=int((mask&(abs(delta[:,0])>1e-8)).sum()),
                    reached=int((mask&r['wide']&~ref).sum()),
                    admitted=int((mask&hit&~ref).sum()),displaced=int((mask&~hit&ref).sum()),
                    missed_opportunity=int((mask&r['wide']&~ref&~hit).sum()),
                    outside=int((mask&~r['wide']).sum()),
                    existing_hit_missed=int((mask&~hit&ref).sum())))
    for name,items in [('errors.csv',errors),('switches.csv',counts),('balance.csv',miss)]:save(name,items)
    write(root/'analysis.json',dict(utc=stamp(),script=filehash(Path(__file__)),gate=filehash(root/'gate10.json'),
        hashes={p:filehash(root/p) for p in ['errors.csv','switches.csv','balance.csv']}))
    print('SEALED',len(errors),len(counts),len(miss))
if __name__=='__main__':summary()
