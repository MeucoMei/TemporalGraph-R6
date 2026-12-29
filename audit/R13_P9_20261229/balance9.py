"""Post-lock descriptive accounting only, no new hypothesis tests."""
from history import *
import csv
import lock9,stat9
def run():
    assert read(root/'recheck9.json')['status']=='PASS'
    gate=read(root/'gate9.json')
    assert gate['lock_sha256']==lock9.check()
    out=[];sealed={}
    for site in sites:
        path=priv/(site+'.npz')
        assert filehash(path)==gate['results'][site]
        with np.load(path,allow_pickle=False) as a:z=dict(a)
        blocks=sorted((priv/(site+'_partial')).glob('*.npz'))
        start=0
        for b in blocks:
            end=int(b.stem)
            with np.load(b,allow_pickle=False) as a:
                for k,v in z.items():assert np.array_equal(v[start:end],a[k])
            start=end
        assert start==len(z['t'])
        sealed[site]=dict(blocks=len(blocks),total=start,sha256=sha(''.join(filehash(b) for b in blocks).encode()))
        act=z['pred_fallback']==0
        delta=z['net']-z['adapt']
        assert np.max(abs(delta[~act]),initial=0)<1e-12
        for group,mask in [('all',np.ones(len(act),bool)),('U',z['U']),('V',~z['U'])]:
            for tag,sel in [('all',mask),('active',act&mask),('fallback',(~act)&mask)]:
                if not sel.any():continue
                d=delta[sel,0];h=delta[sel,3]
                r=dict(site=site,group=group,decision=tag,n=len(d),gain=np.maximum(d,0).sum(),loss=np.maximum(-d,0).sum(),rr_change=d.mean(),hits10_added=np.maximum(h,0).sum(),hits10_lost=np.maximum(-h,0).sum(),hits10_change=h.mean(),
                    improved=int((d>1e-8).sum()),hurt=int((d< -1e-8).sum()),same=int((abs(d)<=1e-8).sum()),min_change=d.min(),max_change=d.max(),tau0=z['tau'][sel].mean())
                for k in ('premium','tau','price','moved'):r[k]=z['pred_'+k][sel].mean()
                r['positive_spend']=int((z['pred_premium'][sel]>1e-7).sum())
                r['realised_less_price']=(d-z['pred_price'][sel]).mean()
                for k in ('net','min_rr','avg_rr','worst_U_RR','worst_U_H10'):
                    r['pred_'+k]=z['pred_'+k][sel].mean() if group=='all' else ''
                r['observed_joint_U_RR']=np.mean(d*z['U'][sel]) if group=='all' else ''
                r['observed_joint_U_H10']=np.mean(h*z['U'][sel]) if group=='all' else ''
                out.append(r)
    stat9.save('balance.csv',out)
    write(root/'balance9.json',dict(status='PASS',time=stamp(),blocks=sealed,code=filehash(Path(__file__)),aggregate=filehash(root/'balance.csv')))
if __name__=='__main__':run()
