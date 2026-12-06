"""CPU candidate preflight on byte-verified Wiki input; no neural predictions."""
from pathlib import Path
import argparse,json,time
from types import SimpleNamespace
import numpy as np
import pandas as pd
from rpns_sampler import RPNSSampler,batches
from replay import prepare,activity

def main():
    p=argparse.ArgumentParser();p.add_argument('--raw',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    s,d,t,n,v,h,hc=prepare(a.raw,a.out)
    data=SimpleNamespace(src=s,dst=d,ts=t,train_end=n,node=np.empty(int(max(s.max(),d.max()))+1))
    sam=[RPNSSampler(data,0,0,m,50,.95) for m in ('rpns90_global','rpns50_pool')]
    ixset=set(np.random.default_rng(7719).choice(n,5000,replace=False).tolist())
    tot=np.zeros(len(data.node),dtype=int);day=tot.copy();month=tot.copy();head=dh=mh=0
    se=np.searchsorted(t,604800.,side='left');sd=np.searchsorted(t,518400.,side='left');whole=np.bincount(d[:se],minlength=len(tot));short=np.bincount(d[sd:se],minlength=len(tot));scale=np.maximum(.1,activity(604800.,short[whole>0],whole[whole>0]).std(axis=0))
    common_rng=np.random.default_rng(np.random.SeedSequence([0,0,11]));tm=time.monotonic();n_checked=0;probes=[]
    for sl in batches(t,0,n):
        drawn=[x.select(sl)[1] for x in sam];i=sl.start
        while i<sl.stop:
            now=t[i];end=int(np.searchsorted(t,now,side='right'));added=d[head:i];np.add.at(tot,added,1);np.add.at(day,added,1);np.add.at(month,added,1)
            dn=int(np.searchsorted(t,now-86400.,side='left'));mn=int(np.searchsorted(t,now-2592000.,side='left'));np.add.at(day,d[dh:dn],-1);np.add.at(month,d[mh:mn],-1);head,dh,mh=i,dn,mn
            cur={}
            for u,w in zip(s[i:end],d[i:end]):cur.setdefault(int(u),set()).add(int(w))
            visible=np.flatnonzero(tot>0)
            for j in range(i,end):
                allow=visible[~np.isin(visible,tuple(cur[int(s[j])]))];L=len(allow);pool=common_rng.choice(allow,min(128,L),replace=False) if L else np.empty(0,int)
                if 0<L<8:common_rng.choice(pool,8-L,replace=True)
                for z in drawn:
                    cand=z[j-sl.start];assert (np.all(cand==0) if not L else (np.all(tot[cand]>0) and not np.isin(cand,tuple(cur[int(s[j])])).any() and (L<8 or len(set(cand))==8)))
                n_checked+=1
                if j in ixset and L>=8:
                    dist=lambda p:np.linalg.norm((activity(now,day[p],month[p])-activity(now,day[d[j]],month[d[j]]))/scale,axis=-1)
                    tam=np.r_[pool[:4],pool[4:][np.argsort(dist(pool[4:]),kind='stable')[:4]]];rp=drawn[1][j-sl.start];glob=drawn[0][j-sl.start];assert np.array_equal(tam[:4],rp[:4])
                    cnt=lambda p:np.abs(np.log1p(tot[p])-np.log1p(tot[d[j]])).mean()
                    probes.append({'event_index':j,'tam_activity_distance':float(dist(tam[4:]).mean()),'rpns50_activity_distance':float(dist(rp[4:]).mean()),'tam_count_distance':float(cnt(tam[4:])),'rpns50_count_distance':float(cnt(rp[4:])),'matched_overlap_fraction':len(set(tam[4:])&set(rp[4:]))/4,'all8_overlap_fraction_rpns90':len(set(tam)&set(glob))/8})
            i=end
    out=[]
    for x in sam:
        assert x.counters['loss_negative_slots']==881848
        out.append({'method':x.method,'seed':0,'epoch':0,'decay_preflight_only':.95,**x.counters})
    df=pd.DataFrame(probes);df.to_csv(a.out/'wiki_probe.csv',index=False);pd.DataFrame(out).to_csv(a.out/'wiki_sampler_budget.csv',index=False)
    audit={'status':'CPU_SAMPLER_PREFLIGHT_PASS','formal_model_training':False,'expected_csv_sha256':h if h=='291b44d59abe3d28c744ba6ae74d246699dc5fee334028d8140a28a13103eecf' else hc,'seed_epoch':[0,0],'query_count':n_checked,'probe_queries':len(df),'probe_means':df.drop(columns='event_index').mean().to_dict(),'numpy':np.__version__,'elapsed_seconds':time.monotonic()-tm,'note':'Fixed decay .95 for CPU preflight only. Formal decay selected using validation. Candidate replay not prediction performance.'};(a.out/'wiki_preflight.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit),flush=True)
if __name__=='__main__':main()

